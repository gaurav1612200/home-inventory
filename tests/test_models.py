import pytest

from home_inventory.models import Item


def test_item_normalizes_fields():
    item = Item(name="  Drill  ", category=" Tools ", location=" Garage ", quantity=2)
    assert item.name == "Drill"
    assert item.category == "tools"
    assert item.location == "garage"
    assert not item.is_low


def test_low_stock_flag():
    assert Item(name="Tape", quantity=1, threshold=1).is_low
    assert not Item(name="Tape", quantity=5, threshold=1).is_low


def test_rejects_empty_name():
    with pytest.raises(ValueError):
        Item(name="   ")


def test_rejects_negative_quantity():
    with pytest.raises(ValueError):
        Item(name="x", quantity=-1)
