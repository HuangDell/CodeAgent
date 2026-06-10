from inventory import items_to_reorder


def test_counts_on_order_inventory():
    items = [
        {"sku": "A-100", "stock": 2, "on_order": 4, "reorder_point": 5},
        {"sku": "B-200", "stock": 2, "on_order": 2, "reorder_point": 5},
    ]
    assert items_to_reorder(items) == ["B-200"]


def test_skips_discontinued_items_and_sorts_skus():
    items = [
        {"sku": "Z-900", "stock": 0, "reorder_point": 10, "discontinued": True},
        {"sku": "M-500", "stock": 1, "reorder_point": 3},
        {"sku": "A-100", "stock": 1, "reorder_point": 3},
    ]
    assert items_to_reorder(items) == ["A-100", "M-500"]
