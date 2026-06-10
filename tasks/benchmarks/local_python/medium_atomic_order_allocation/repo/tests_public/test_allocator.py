from allocator import allocate_orders


def test_allocates_fifo_batches():
    stock = [
        {"batch_id": "new", "sku": "pen", "quantity": 5, "received_at": 2},
        {"batch_id": "old", "sku": "pen", "quantity": 3, "received_at": 1},
    ]
    orders = [{"order_id": "o1", "sku": "pen", "quantity": 6, "priority": 1, "created_at": 1}]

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


def test_backorder_does_not_consume_stock():
    stock = [{"batch_id": "b1", "sku": "pen", "quantity": 2, "received_at": 1}]
    orders = [{"order_id": "o1", "sku": "pen", "quantity": 3, "priority": 1, "created_at": 1}]

    assert allocate_orders(stock, orders) == [
        {"order_id": "o1", "status": "backordered", "allocations": []}
    ]
    assert stock == [{"batch_id": "b1", "sku": "pen", "quantity": 2, "received_at": 1}]


def test_orders_are_processed_by_priority_then_created_at():
    stock = [{"batch_id": "b1", "sku": "pen", "quantity": 5, "received_at": 1}]
    orders = [
        {"order_id": "later", "sku": "pen", "quantity": 2, "priority": 2, "created_at": 1},
        {"order_id": "first", "sku": "pen", "quantity": 2, "priority": 1, "created_at": 9},
    ]

    assert allocate_orders(stock, orders)[0]["order_id"] == "first"


def test_orders_with_same_priority_use_created_at():
    stock = [{"batch_id": "b1", "sku": "pen", "quantity": 5, "received_at": 1}]
    orders = [
        {"order_id": "later", "sku": "pen", "quantity": 1, "priority": 1, "created_at": 2},
        {"order_id": "earlier", "sku": "pen", "quantity": 1, "priority": 1, "created_at": 1},
    ]

    assert [record["order_id"] for record in allocate_orders(stock, orders)] == ["earlier", "later"]
