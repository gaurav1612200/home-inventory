"""Pretty-print helpers for the CLI."""

from __future__ import annotations

from typing import Iterable, List, Sequence

from .models import Item


def format_item(item: Item, *, verbose: bool = False) -> str:
    flag = " [LOW]" if item.is_low else ""
    base = (
        f"{item.name}: {item.quantity} {item.unit} "
        f"({item.category} @ {item.location}){flag}"
    )
    if not verbose:
        return base
    notes = f"  notes: {item.notes}" if item.notes else "  notes: —"
    return (
        f"{base}\n"
        f"  threshold: {item.threshold}\n"
        f"{notes}\n"
        f"  updated: {item.updated_at}"
    )


def format_table(items: Sequence[Item]) -> str:
    if not items:
        return "(no items)"
    headers = ("NAME", "QTY", "UNIT", "CATEGORY", "LOCATION", "STATUS")
    rows: List[Sequence[str]] = [headers]
    for it in items:
        rows.append(
            (
                it.name,
                str(it.quantity),
                it.unit,
                it.category,
                it.location,
                "LOW" if it.is_low else "ok",
            )
        )
    widths = [max(len(r[i]) for r in rows) for i in range(len(headers))]
    lines: List[str] = []
    for idx, row in enumerate(rows):
        line = "  ".join(cell.ljust(widths[i]) for i, cell in enumerate(row))
        lines.append(line)
        if idx == 0:
            lines.append("  ".join("-" * w for w in widths))
    return "\n".join(lines)


def format_summary(summary: dict) -> str:
    lines = [
        f"Database : {summary['db_path']}",
        f"Items    : {summary['total_items']}",
        f"Units    : {summary['total_units']}",
        f"Low stock: {summary['low_stock_items']}",
        "By category:",
    ]
    for key, val in summary["by_category"].items():
        lines.append(f"  - {key}: {val}")
    if not summary["by_category"]:
        lines.append("  (none)")
    lines.append("By location:")
    for key, val in summary["by_location"].items():
        lines.append(f"  - {key}: {val}")
    if not summary["by_location"]:
        lines.append("  (none)")
    return "\n".join(lines)
