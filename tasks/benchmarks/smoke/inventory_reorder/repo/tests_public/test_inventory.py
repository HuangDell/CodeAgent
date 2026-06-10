from inventory import items_to_reorder


def test_reorders_when_stock_equals_reorder_point():
    items = [
        {"sku": "A-100", "stock": 5, "reorder_point": 5},
        {"sku": "B-200", "stock": 6, "reorder_point": 5},
    ]
    assert items_to_reorder(items) == ["A-100"]


def test_does_not_reorder_when_stock_is_above_point():
    items = [{"sku": "C-300", "stock": 10, "reorder_point": 4}]
    assert items_to_reorder(items) == []
