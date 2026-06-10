def reserve_items(inventory, requests):
    lots = sorted(inventory, key=lambda lot: lot["received_at"])
    ordered_requests = sorted(requests, key=lambda request: (request["priority"], request["requested_at"]))
    results = []

    for request in ordered_requests:
        remaining = request["quantity"]
        reservations = []
        for lot in lots:
            if lot["sku"] != request["sku"] or lot["available"] <= 0:
                continue
            reserved = min(lot["available"], remaining)
            lot["available"] -= reserved
            remaining -= reserved
            reservations.append({"lot_id": lot["lot_id"], "quantity": reserved})
            if remaining == 0:
                break
        if remaining == 0:
            results.append({"request_id": request["request_id"], "status": "reserved", "reservations": reservations})
        else:
            results.append({"request_id": request["request_id"], "status": "waitlisted", "reservations": []})

    return results
