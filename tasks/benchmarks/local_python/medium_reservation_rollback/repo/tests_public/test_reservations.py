from reservations import reserve_items


def test_reserves_fifo_lots():
    inventory = [
        {"lot_id": "new", "sku": "book", "available": 4, "received_at": 2},
        {"lot_id": "old", "sku": "book", "available": 2, "received_at": 1},
    ]
    requests = [{"request_id": "r1", "sku": "book", "quantity": 5, "priority": 1, "requested_at": 1}]

    assert reserve_items(inventory, requests) == [
        {
            "request_id": "r1",
            "status": "reserved",
            "reservations": [
                {"lot_id": "old", "quantity": 2},
                {"lot_id": "new", "quantity": 3},
            ],
        }
    ]


def test_waitlisted_request_does_not_reduce_inventory():
    inventory = [{"lot_id": "l1", "sku": "book", "available": 2, "received_at": 1}]
    requests = [{"request_id": "r1", "sku": "book", "quantity": 3, "priority": 1, "requested_at": 1}]

    assert reserve_items(inventory, requests) == [
        {"request_id": "r1", "status": "waitlisted", "reservations": []}
    ]
    assert inventory == [{"lot_id": "l1", "sku": "book", "available": 2, "received_at": 1}]


def test_requests_are_processed_by_priority():
    inventory = [{"lot_id": "l1", "sku": "book", "available": 4, "received_at": 1}]
    requests = [
        {"request_id": "low", "sku": "book", "quantity": 1, "priority": 2, "requested_at": 1},
        {"request_id": "high", "sku": "book", "quantity": 1, "priority": 1, "requested_at": 2},
    ]

    assert reserve_items(inventory, requests)[0]["request_id"] == "high"


def test_requests_with_same_priority_use_requested_at():
    inventory = [{"lot_id": "l1", "sku": "book", "available": 4, "received_at": 1}]
    requests = [
        {"request_id": "later", "sku": "book", "quantity": 1, "priority": 1, "requested_at": 2},
        {"request_id": "earlier", "sku": "book", "quantity": 1, "priority": 1, "requested_at": 1},
    ]

    assert [record["request_id"] for record in reserve_items(inventory, requests)] == ["earlier", "later"]
