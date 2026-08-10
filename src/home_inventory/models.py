"""Domain models for inventory items."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, Optional


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


@dataclass
class Item:
    """A single inventory row."""

    name: str
    category: str = "general"
    location: str = "unassigned"
    quantity: int = 1
    threshold: int = 1
    notes: str = ""
    unit: str = "pcs"
    created_at: str = field(default_factory=utc_now_iso)
    updated_at: str = field(default_factory=utc_now_iso)
    id: Optional[int] = None

    def __post_init__(self) -> None:
        self.name = (self.name or "").strip()
        self.category = (self.category or "general").strip().lower() or "general"
        self.location = (self.location or "unassigned").strip().lower() or "unassigned"
        self.notes = (self.notes or "").strip()
        self.unit = (self.unit or "pcs").strip() or "pcs"
        self.quantity = int(self.quantity)
        self.threshold = int(self.threshold)
        if not self.name:
            raise ValueError("item name is required")
        if self.quantity < 0:
            raise ValueError("quantity cannot be negative")
        if self.threshold < 0:
            raise ValueError("threshold cannot be negative")

    @property
    def is_low(self) -> bool:
        return self.quantity <= self.threshold

    def touch(self) -> None:
        self.updated_at = utc_now_iso()

    def to_row(self) -> Dict[str, Any]:
        data = asdict(self)
        return data

    @classmethod
    def from_row(cls, row: Dict[str, Any]) -> "Item":
        return cls(
            id=row.get("id"),
            name=row["name"],
            category=row.get("category") or "general",
            location=row.get("location") or "unassigned",
            quantity=int(row.get("quantity") or 0),
            threshold=int(row.get("threshold") or 1),
            notes=row.get("notes") or "",
            unit=row.get("unit") or "pcs",
            created_at=row.get("created_at") or utc_now_iso(),
            updated_at=row.get("updated_at") or utc_now_iso(),
        )
