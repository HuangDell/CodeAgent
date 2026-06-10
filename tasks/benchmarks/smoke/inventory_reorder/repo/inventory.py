def items_to_reorder(items):
    """Return SKUs that need more inventory."""
    result = []
    for item in items:
        if item["stock"] < item["reorder_point"]:
            result.append(item["sku"])
    return result
