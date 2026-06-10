from allocator import allocate_orders


def test_allocates_fifo_batches_for_single_order():
    stock = [
        {"batch_id": "new", "sku": "pen", "quantity": 5, "received_at": 2},
        {"batch_id": "old", "sku": "pen", "quantity": 3, "received_at": 1},
    ]
    orders = [
        {"order_id": "o1", "sku": "pen", "quantity": 6, "priority": 1, "created_at": 10},
    ]

    assert allocate_orders(stock, orders) == [
        {
            "order_id": "o1",
            "status": "fulfilled",
            "allocations": [
                {"batch_id": "old", "quantity": 3},
                {"batch_id": "new", "quantity": 3},
            ],
        }
    ]


def test_backorders_when_not_enough_stock():
    stock = [{"batch_id": "b1", "sku": "pen", "quantity": 2, "received_at": 1}]
    orders = [
        {"order_id": "o1", "sku": "pen", "quantity": 3, "priority": 1, "created_at": 10},
    ]

    assert allocate_orders(stock, orders) == [
        {"order_id": "o1", "status": "backordered", "allocations": []}
    ]
