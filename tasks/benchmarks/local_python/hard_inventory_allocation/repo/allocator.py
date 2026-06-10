from models import allocation_record, backorder_record


def allocate_orders(stock_batches, orders):
    """Allocate stock batches to orders."""
    results = []
    for order in orders:
        remaining = order["quantity"]
        allocations = []
        for batch in stock_batches:
            if batch["sku"] != order["sku"] or batch["quantity"] <= 0:
                continue
            take = min(batch["quantity"], remaining)
            batch["quantity"] -= take
            remaining -= take
            allocations.append({"batch_id": batch["batch_id"], "quantity": take})
            if remaining == 0:
                break
        if remaining == 0:
            results.append(allocation_record(order["order_id"], allocations))
        else:
            results.append(backorder_record(order["order_id"]))
    return results
