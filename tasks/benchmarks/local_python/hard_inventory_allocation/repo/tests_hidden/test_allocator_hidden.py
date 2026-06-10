from allocator import allocate_orders


def test_processes_orders_by_priority_then_created_at():
    stock = [{"batch_id": "b1", "sku": "pen", "quantity": 5, "received_at": 1}]
    orders = [
        {"order_id": "low", "sku": "pen", "quantity": 5, "priority": 5, "created_at": 1},
        {"order_id": "high", "sku": "pen", "quantity": 2, "priority": 1, "created_at": 2},
    ]

    assert allocate_orders(stock, orders) == [
        {
            "order_id": "high",
            "status": "fulfilled",
            "allocations": [{"batch_id": "b1", "quantity": 2}],
        },
        {
            "order_id": "low",
            "status": "backordered",
            "allocations": [],
        },
    ]


def test_backordered_order_does_not_consume_stock():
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
