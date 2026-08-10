"""SQLite persistence layer."""

from __future__ import annotations

import csv
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Dict, Iterable, Iterator, List, Optional, Sequence, Tuple

from .models import Item, utc_now_iso

SCHEMA = """
CREATE TABLE IF NOT EXISTS items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL COLLATE NOCASE,
    category TEXT NOT NULL DEFAULT 'general',
    location TEXT NOT NULL DEFAULT 'unassigned',
    quantity INTEGER NOT NULL DEFAULT 0 CHECK (quantity >= 0),
    threshold INTEGER NOT NULL DEFAULT 1 CHECK (threshold >= 0),
    notes TEXT NOT NULL DEFAULT '',
    unit TEXT NOT NULL DEFAULT 'pcs',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_items_name ON items(name);
CREATE INDEX IF NOT EXISTS idx_items_category ON items(category);
CREATE INDEX IF NOT EXISTS idx_items_location ON items(location);
"""


class InventoryStore:
    """CRUD and reporting against a local SQLite file."""

    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path).expanduser().resolve()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    @contextmanager
    def _cursor(self) -> Iterator[sqlite3.Cursor]:
        conn = self._connect()
        try:
            cur = conn.cursor()
            yield cur
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_db(self) -> None:
        with self._cursor() as cur:
            cur.executescript(SCHEMA)

    def add(self, item: Item) -> Item:
        item.touch()
        with self._cursor() as cur:
            try:
                cur.execute(
                    """
                    INSERT INTO items
                    (name, category, location, quantity, threshold, notes, unit, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        item.name,
                        item.category,
                        item.location,
                        item.quantity,
                        item.threshold,
                        item.notes,
                        item.unit,
                        item.created_at,
                        item.updated_at,
                    ),
                )
                item.id = int(cur.lastrowid)
            except sqlite3.IntegrityError as exc:
                raise ValueError(f"item already exists: {item.name}") from exc
        return item

    def get(self, name: str) -> Optional[Item]:
        with self._cursor() as cur:
            cur.execute("SELECT * FROM items WHERE name = ? COLLATE NOCASE", (name.strip(),))
            row = cur.fetchone()
        return Item.from_row(dict(row)) if row else None

    def get_by_id(self, item_id: int) -> Optional[Item]:
        with self._cursor() as cur:
            cur.execute("SELECT * FROM items WHERE id = ?", (item_id,))
            row = cur.fetchone()
        return Item.from_row(dict(row)) if row else None

    def list(
        self,
        category: Optional[str] = None,
        location: Optional[str] = None,
        low_only: bool = False,
    ) -> List[Item]:
        clauses: List[str] = []
        params: List[object] = []
        if category:
            clauses.append("category = ?")
            params.append(category.strip().lower())
        if location:
            clauses.append("location = ?")
            params.append(location.strip().lower())
        if low_only:
            clauses.append("quantity <= threshold")
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"SELECT * FROM items {where} ORDER BY name COLLATE NOCASE"
        with self._cursor() as cur:
            cur.execute(sql, params)
            rows = cur.fetchall()
        return [Item.from_row(dict(r)) for r in rows]

    def search(self, query: str) -> List[Item]:
        q = f"%{(query or '').strip()}%"
        if q == "%%":
            return self.list()
        with self._cursor() as cur:
            cur.execute(
                """
                SELECT * FROM items
                WHERE name LIKE ? COLLATE NOCASE
                   OR notes LIKE ? COLLATE NOCASE
                   OR category LIKE ? COLLATE NOCASE
                   OR location LIKE ? COLLATE NOCASE
                ORDER BY name COLLATE NOCASE
                """,
                (q, q, q, q),
            )
            rows = cur.fetchall()
        return [Item.from_row(dict(r)) for r in rows]

    def update(self, name: str, **fields: object) -> Item:
        current = self.get(name)
        if not current:
            raise KeyError(f"item not found: {name}")
        allowed = {
            "name",
            "category",
            "location",
            "quantity",
            "threshold",
            "notes",
            "unit",
        }
        data = current.to_row()
        for key, value in fields.items():
            if key not in allowed:
                raise ValueError(f"unsupported field: {key}")
            if value is not None:
                data[key] = value
        data["updated_at"] = utc_now_iso()
        updated = Item.from_row(data)
        with self._cursor() as cur:
            try:
                cur.execute(
                    """
                    UPDATE items SET
                        name = ?, category = ?, location = ?, quantity = ?,
                        threshold = ?, notes = ?, unit = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (
                        updated.name,
                        updated.category,
                        updated.location,
                        updated.quantity,
                        updated.threshold,
                        updated.notes,
                        updated.unit,
                        updated.updated_at,
                        current.id,
                    ),
                )
            except sqlite3.IntegrityError as exc:
                raise ValueError(f"item already exists: {updated.name}") from exc
        updated.id = current.id
        return updated

    def remove(self, name: str) -> bool:
        with self._cursor() as cur:
            cur.execute("DELETE FROM items WHERE name = ? COLLATE NOCASE", (name.strip(),))
            return cur.rowcount > 0

    def adjust(self, name: str, delta: int) -> Item:
        item = self.get(name)
        if not item:
            raise KeyError(f"item not found: {name}")
        new_qty = item.quantity + int(delta)
        if new_qty < 0:
            raise ValueError(
                f"adjustment would make quantity negative ({item.quantity} + {delta})"
            )
        return self.update(name, quantity=new_qty)

    def set_quantity(self, name: str, quantity: int) -> Item:
        return self.update(name, quantity=int(quantity))

    def count(self) -> int:
        with self._cursor() as cur:
            cur.execute("SELECT COUNT(*) AS c FROM items")
            return int(cur.fetchone()["c"])

    def summary(self) -> Dict[str, object]:
        items = self.list()
        by_category: Dict[str, int] = {}
        by_location: Dict[str, int] = {}
        total_units = 0
        low = 0
        for it in items:
            by_category[it.category] = by_category.get(it.category, 0) + 1
            by_location[it.location] = by_location.get(it.location, 0) + 1
            total_units += it.quantity
            if it.is_low:
                low += 1
        return {
            "total_items": len(items),
            "total_units": total_units,
            "low_stock_items": low,
            "by_category": dict(sorted(by_category.items())),
            "by_location": dict(sorted(by_location.items())),
            "db_path": str(self.db_path),
        }

    def export_csv(self, path: str | Path) -> int:
        path = Path(path)
        items = self.list()
        fieldnames = [
            "name",
            "category",
            "location",
            "quantity",
            "threshold",
            "unit",
            "notes",
            "created_at",
            "updated_at",
        ]
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=fieldnames)
            writer.writeheader()
            for it in items:
                row = {k: getattr(it, k) for k in fieldnames}
                writer.writerow(row)
        return len(items)

    def import_csv(
        self, path: str | Path, *, dry_run: bool = False, upsert: bool = True
    ) -> Tuple[int, int, List[str]]:
        """Import rows from CSV. Returns (added, updated, errors)."""
        path = Path(path)
        added = updated = 0
        errors: List[str] = []
        with path.open(newline="", encoding="utf-8") as fh:
            reader = csv.DictReader(fh)
            if not reader.fieldnames or "name" not in reader.fieldnames:
                raise ValueError("CSV must include a 'name' column")
            for i, raw in enumerate(reader, start=2):
                try:
                    name = (raw.get("name") or "").strip()
                    if not name:
                        raise ValueError("empty name")
                    payload = {
                        "category": (raw.get("category") or "general").strip(),
                        "location": (raw.get("location") or "unassigned").strip(),
                        "quantity": int(raw.get("quantity") or 0),
                        "threshold": int(raw.get("threshold") or 1),
                        "unit": (raw.get("unit") or "pcs").strip(),
                        "notes": (raw.get("notes") or "").strip(),
                    }
                    existing = self.get(name)
                    if existing:
                        if not upsert:
                            raise ValueError("duplicate name and upsert disabled")
                        if not dry_run:
                            self.update(name, **payload)
                        updated += 1
                    else:
                        if not dry_run:
                            self.add(Item(name=name, **payload))
                        added += 1
                except Exception as exc:  # keep importing remaining rows
                    errors.append(f"line {i}: {exc}")
        return added, updated, errors


def default_db_path() -> Path:
    env = os.environ.get("HOME_INVENTORY_DB")
    if env:
        return Path(env).expanduser()
    return Path.cwd() / "data" / "inventory.db"
