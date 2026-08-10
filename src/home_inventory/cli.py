"""Command-line interface for Home Inventory."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import List, Optional

from . import __version__
from .formatting import format_item, format_summary, format_table
from .models import Item
from .storage import InventoryStore, default_db_path


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="home-inventory",
        description="Offline personal home inventory manager (SQLite).",
    )
    p.add_argument(
        "--db",
        default=None,
        help="Path to SQLite database (default: ./data/inventory.db or HOME_INVENTORY_DB)",
    )
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")

    sub = p.add_subparsers(dest="command", required=True)

    add = sub.add_parser("add", help="Add a new item")
    add.add_argument("name")
    add.add_argument("--category", "-c", default="general")
    add.add_argument("--location", "-l", default="unassigned")
    add.add_argument("--qty", "-q", type=int, default=1)
    add.add_argument("--threshold", "-t", type=int, default=1)
    add.add_argument("--unit", "-u", default="pcs")
    add.add_argument("--notes", "-n", default="")

    ls = sub.add_parser("list", help="List items")
    ls.add_argument("--category", "-c")
    ls.add_argument("--location", "-l")
    ls.add_argument("--low", action="store_true", help="Only low-stock items")

    get = sub.add_parser("get", help="Show one item")
    get.add_argument("name")
    get.add_argument("--verbose", "-v", action="store_true")

    search = sub.add_parser("search", help="Search by name/notes/category/location")
    search.add_argument("query")

    low = sub.add_parser("low-stock", help="List items at or below threshold")

    upd = sub.add_parser("update", help="Update item fields")
    upd.add_argument("name")
    upd.add_argument("--new-name")
    upd.add_argument("--category", "-c")
    upd.add_argument("--location", "-l")
    upd.add_argument("--threshold", "-t", type=int)
    upd.add_argument("--unit", "-u")
    upd.add_argument("--notes", "-n")

    adj = sub.add_parser("adjust", help="Change quantity by a delta (+/-)")
    adj.add_argument("name")
    adj.add_argument("delta", type=int)

    sq = sub.add_parser("set-qty", help="Set absolute quantity")
    sq.add_argument("name")
    sq.add_argument("quantity", type=int)

    rm = sub.add_parser("remove", help="Delete an item")
    rm.add_argument("name")
    rm.add_argument("--yes", action="store_true", help="Skip confirmation prompt")

    sub.add_parser("report", help="Print inventory summary")

    ex = sub.add_parser("export", help="Export to CSV")
    ex.add_argument("path", nargs="?", default="inventory_export.csv")

    im = sub.add_parser("import", help="Import from CSV")
    im.add_argument("path")
    im.add_argument("--dry-run", action="store_true")
    im.add_argument("--no-upsert", action="store_true", help="Fail on existing names")

    sub.add_parser("demo", help="Load a small sample inventory (idempotent)")

    return p


def _store(args: argparse.Namespace) -> InventoryStore:
    db = Path(args.db) if args.db else default_db_path()
    return InventoryStore(db)


def cmd_add(store: InventoryStore, args: argparse.Namespace) -> int:
    item = Item(
        name=args.name,
        category=args.category,
        location=args.location,
        quantity=args.qty,
        threshold=args.threshold,
        unit=args.unit,
        notes=args.notes,
    )
    store.add(item)
    print(f"added: {format_item(item)}")
    return 0


def cmd_list(store: InventoryStore, args: argparse.Namespace) -> int:
    items = store.list(
        category=args.category, location=args.location, low_only=args.low
    )
    print(format_table(items))
    print(f"\n{len(items)} item(s)")
    return 0


def cmd_get(store: InventoryStore, args: argparse.Namespace) -> int:
    item = store.get(args.name)
    if not item:
        print(f"not found: {args.name}", file=sys.stderr)
        return 1
    print(format_item(item, verbose=args.verbose))
    return 0


def cmd_search(store: InventoryStore, args: argparse.Namespace) -> int:
    items = store.search(args.query)
    print(format_table(items))
    print(f"\n{len(items)} match(es)")
    return 0


def cmd_low(store: InventoryStore, args: argparse.Namespace) -> int:
    items = store.list(low_only=True)
    print(format_table(items))
    print(f"\n{len(items)} low-stock item(s)")
    return 0


def cmd_update(store: InventoryStore, args: argparse.Namespace) -> int:
    fields = {}
    if args.new_name:
        fields["name"] = args.new_name
    if args.category is not None:
        fields["category"] = args.category
    if args.location is not None:
        fields["location"] = args.location
    if args.threshold is not None:
        fields["threshold"] = args.threshold
    if args.unit is not None:
        fields["unit"] = args.unit
    if args.notes is not None:
        fields["notes"] = args.notes
    if not fields:
        print("nothing to update; pass at least one field", file=sys.stderr)
        return 2
    item = store.update(args.name, **fields)
    print(f"updated: {format_item(item, verbose=True)}")
    return 0


def cmd_adjust(store: InventoryStore, args: argparse.Namespace) -> int:
    item = store.adjust(args.name, args.delta)
    print(f"adjusted: {format_item(item)}")
    return 0


def cmd_set_qty(store: InventoryStore, args: argparse.Namespace) -> int:
    item = store.set_quantity(args.name, args.quantity)
    print(f"set: {format_item(item)}")
    return 0


def cmd_remove(store: InventoryStore, args: argparse.Namespace) -> int:
    if not args.yes:
        confirm = input(f"Delete '{args.name}'? [y/N] ").strip().lower()
        if confirm not in {"y", "yes"}:
            print("cancelled")
            return 0
    ok = store.remove(args.name)
    if not ok:
        print(f"not found: {args.name}", file=sys.stderr)
        return 1
    print(f"removed: {args.name}")
    return 0


def cmd_report(store: InventoryStore, args: argparse.Namespace) -> int:
    print(format_summary(store.summary()))
    return 0


def cmd_export(store: InventoryStore, args: argparse.Namespace) -> int:
    n = store.export_csv(args.path)
    print(f"exported {n} item(s) -> {args.path}")
    return 0


def cmd_import(store: InventoryStore, args: argparse.Namespace) -> int:
    added, updated, errors = store.import_csv(
        args.path, dry_run=args.dry_run, upsert=not args.no_upsert
    )
    mode = "dry-run " if args.dry_run else ""
    print(f"{mode}import complete: added={added}, updated={updated}, errors={len(errors)}")
    for err in errors:
        print(f"  ! {err}", file=sys.stderr)
    return 1 if errors else 0


def cmd_demo(store: InventoryStore, args: argparse.Namespace) -> int:
    samples = [
        Item("Phillips screwdriver", "tools", "garage shelf a", 2, 1, "medium tip"),
        Item("Flat screwdriver", "tools", "garage shelf a", 1, 1),
        Item("AA batteries", "supplies", "kitchen drawer", 6, 4, unit="pcs"),
        Item("LED bulbs 9W", "supplies", "closet box", 3, 2, unit="pcs"),
        Item("First-aid kit", "safety", "hallway cabinet", 1, 1),
        Item("Printer paper A4", "office", "desk drawer", 1, 1, unit="ream"),
    ]
    created = 0
    for sample in samples:
        if store.get(sample.name):
            continue
        store.add(sample)
        created += 1
    print(f"demo ready ({created} new item(s), {store.count()} total)")
    print(format_table(store.list()))
    return 0


COMMANDS = {
    "add": cmd_add,
    "list": cmd_list,
    "get": cmd_get,
    "search": cmd_search,
    "low-stock": cmd_low,
    "update": cmd_update,
    "adjust": cmd_adjust,
    "set-qty": cmd_set_qty,
    "remove": cmd_remove,
    "report": cmd_report,
    "export": cmd_export,
    "import": cmd_import,
    "demo": cmd_demo,
}


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    store = _store(args)
    try:
        return COMMANDS[args.command](store, args)
    except (ValueError, KeyError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
