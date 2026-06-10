from cart import calculate_total


def test_defaults_quantity_to_one():
    assert calculate_total([{"price": 12.5}]) == 12.5


def test_applies_item_discounts_before_tax():
    items = [
        {"price": 100.0, "quantity": 2, "discount": 0.25},
        {"price": 12.5, "quantity": 1},
    ]
    assert calculate_total(items, tax_rate=0.08) == 175.5
