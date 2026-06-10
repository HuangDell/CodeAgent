def allocate_orders(stock_batches, orders):
    results = []
    batches = sorted(stock_batches, key=lambda batch: batch["received_at"])
    ordered = sorted(orders, key=lambda order: (order["priority"], order["created_at"]))

    for order in ordered:
        remaining = order["quantity"]
        allocations = []
        for batch in batches:
            if batch["sku"] != order["sku"] or batch["quantity"] <= 0:
                continue
            quantity = min(batch["quantity"], remaining)
            batch["quantity"] -= quantity
            remaining -= quantity
            allocations.append({"batch_id": batch["batch_id"], "quantity": quantity})
            if remaining == 0:
                break
        if remaining == 0:
            results.append({"order_id": order["order_id"], "status": "fulfilled", "allocations": allocations})
        else:
            results.append({"order_id": order["order_id"], "status": "backordered", "allocations": []})

    return results
