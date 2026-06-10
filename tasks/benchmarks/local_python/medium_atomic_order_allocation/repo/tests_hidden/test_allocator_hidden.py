from allocator import allocate_orders


def test_backordered_large_order_leaves_stock_for_later_order():
    stock = [{"batch_id": "b1", "sku": "pen", "quantity": 4, "received_at": 1}]
    orders = [
        {"order_id": "too-big", "sku": "pen", "quantity": 5, "priority": 1, "created_at": 1},
        {"order_id": "fits", "sku": "pen", "quantity": 4, "priority": 2, "created_at": 2},
    ]

    assert allocate_orders(stock, orders) == [
        {"order_id": "too-big", "status": "backordered", "allocations": []},
        {
            "order_id": "fits",
            "status": "fulfilled",
            "allocations": [{"batch_id": "b1", "quantity": 4}],
        },
    ]


def test_partial_sku_match_is_not_used_for_other_sku():
    stock = [
        {"batch_id": "pen-small", "sku": "pen", "quantity": 2, "received_at": 1},
        {"batch_id": "pencil", "sku": "pencil", "quantity": 9, "received_at": 1},
    ]
    orders = [{"order_id": "pens", "sku": "pen", "quantity": 3, "priority": 1, "created_at": 1}]

    assert allocate_orders(stock, orders) == [
        {"order_id": "pens", "status": "backordered", "allocations": []}
    ]
    assert stock[0]["quantity"] == 2
