import csv
from pathlib import Path

import pytest

from home_inventory.models import Item
from home_inventory.storage import InventoryStore


@pytest.fixture
def store(tmp_path: Path) -> InventoryStore:
    return InventoryStore(tmp_path / "test.db")


def test_add_get_list(store: InventoryStore):
    store.add(Item(name="Hammer", category="tools", location="bench", quantity=1))
    store.add(Item(name="Nails", category="supplies", location="bench", quantity=100, threshold=20))
    assert store.count() == 2
    assert store.get("hammer").name == "Hammer"
    tools = store.list(category="tools")
    assert len(tools) == 1
    assert tools[0].name == "Hammer"


def test_duplicate_rejected(store: InventoryStore):
    store.add(Item(name="Saw"))
    with pytest.raises(ValueError):
        store.add(Item(name="saw"))


def test_adjust_and_low_stock(store: InventoryStore):
    store.add(Item(name="Batteries", quantity=5, threshold=3))
    store.adjust("Batteries", -3)
    item = store.get("Batteries")
    assert item.quantity == 2
    assert item.is_low
    low = store.list(low_only=True)
    assert [i.name for i in low] == ["Batteries"]
    with pytest.raises(ValueError):
        store.adjust("Batteries", -10)


def test_update_remove_search(store: InventoryStore):
    store.add(Item(name="Wrench", notes="metric set", category="tools"))
    store.update("Wrench", location="toolbox", notes="8-19mm")
    found = store.search("19mm")
    assert len(found) == 1
    assert found[0].location == "toolbox"
    assert store.remove("Wrench")
    assert store.get("Wrench") is None


def test_summary(store: InventoryStore):
    store.add(Item(name="A", category="tools", location="g1", quantity=2))
    store.add(Item(name="B", category="tools", location="g2", quantity=1, threshold=1))
    s = store.summary()
    assert s["total_items"] == 2
    assert s["total_units"] == 3
    assert s["low_stock_items"] == 1
    assert s["by_category"]["tools"] == 2


def test_csv_roundtrip(store: InventoryStore, tmp_path: Path):
    store.add(Item(name="Glue", category="supplies", quantity=2, threshold=1))
    export_path = tmp_path / "out.csv"
    assert store.export_csv(export_path) == 1

    store2 = InventoryStore(tmp_path / "other.db")
    added, updated, errors = store2.import_csv(export_path)
    assert errors == []
    assert added == 1 and updated == 0
    assert store2.get("Glue").quantity == 2

    # upsert path
    with export_path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(
            fh,
            fieldnames=["name", "category", "location", "quantity", "threshold", "unit", "notes"],
        )
        w.writeheader()
        w.writerow(
            {
                "name": "Glue",
                "category": "supplies",
                "location": "shelf",
                "quantity": 9,
                "threshold": 2,
                "unit": "pcs",
                "notes": "wood glue",
            }
        )
    added, updated, errors = store2.import_csv(export_path)
    assert added == 0 and updated == 1 and errors == []
    assert store2.get("Glue").quantity == 9
