from cart import calculate_total


def test_uses_item_quantities():
    items = [
        {"price": 10.0, "quantity": 2},
        {"price": 5.0, "quantity": 3},
    ]
    assert calculate_total(items) == 35.0


def test_applies_tax_after_subtotal():
    items = [{"price": 20.0, "quantity": 2}]
    assert calculate_total(items, tax_rate=0.1) == 44.0
