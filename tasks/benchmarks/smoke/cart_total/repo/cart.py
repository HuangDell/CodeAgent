def calculate_total(items, tax_rate=0.0):
    """Calculate a shopping cart total."""
    subtotal = 0.0
    for item in items:
        subtotal += item["price"]
    return round(subtotal * (1 + tax_rate), 2)
