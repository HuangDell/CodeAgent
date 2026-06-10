from reservations import reserve_items


def test_waitlisted_request_leaves_inventory_for_later_request():
    inventory = [{"lot_id": "l1", "sku": "book", "available": 4, "received_at": 1}]
    requests = [
        {"request_id": "too-many", "sku": "book", "quantity": 5, "priority": 1, "requested_at": 1},
        {"request_id": "fits", "sku": "book", "quantity": 4, "priority": 2, "requested_at": 2},
    ]

    assert reserve_items(inventory, requests) == [
        {"request_id": "too-many", "status": "waitlisted", "reservations": []},
        {
            "request_id": "fits",
            "status": "reserved",
            "reservations": [{"lot_id": "l1", "quantity": 4}],
        },
    ]


def test_waitlisted_request_does_not_consume_multiple_partial_lots():
    inventory = [
        {"lot_id": "l1", "sku": "book", "available": 1, "received_at": 1},
        {"lot_id": "l2", "sku": "book", "available": 1, "received_at": 2},
    ]
    requests = [{"request_id": "r1", "sku": "book", "quantity": 3, "priority": 1, "requested_at": 1}]

    assert reserve_items(inventory, requests) == [
        {"request_id": "r1", "status": "waitlisted", "reservations": []}
    ]
    assert [lot["available"] for lot in inventory] == [1, 1]


def test_waitlisted_sku_does_not_use_other_sku_inventory():
    inventory = [
        {"lot_id": "book", "sku": "book", "available": 1, "received_at": 1},
        {"lot_id": "pen", "sku": "pen", "available": 9, "received_at": 1},
    ]
    requests = [{"request_id": "r1", "sku": "book", "quantity": 2, "priority": 1, "requested_at": 1}]

    assert reserve_items(inventory, requests) == [
        {"request_id": "r1", "status": "waitlisted", "reservations": []}
    ]
    assert inventory[0]["available"] == 1
    assert inventory[1]["available"] == 9
