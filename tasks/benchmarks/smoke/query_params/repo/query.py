def parse_query(query):
    """Parse a query string into key-value pairs."""
    params = {}
    query = query.lstrip("?")
    if not query:
        return params

    for field in query.split("&"):
        if not field:
            continue
        key, value = field.split("=", 1)
        params[key] = value
    return params
