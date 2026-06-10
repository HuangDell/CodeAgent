def allocation_record(order_id, allocations):
    return {
        "order_id": order_id,
        "status": "fulfilled",
        "allocations": allocations,
    }


def backorder_record(order_id):
    return {
        "order_id": order_id,
        "status": "backordered",
        "allocations": [],
    }
