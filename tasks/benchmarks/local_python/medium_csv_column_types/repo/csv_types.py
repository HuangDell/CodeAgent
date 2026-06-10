def infer_column_types(rows):
    """Infer simple CSV column types from row dictionaries."""
    if not rows:
        return {}

    first_row = rows[0]
    inferred = {}
    for column, value in first_row.items():
        inferred[column] = _value_type(value)
    return inferred


def _value_type(value):
    value = value.strip()
    if value in {"true", "false"}:
        return "bool"
    try:
        int(value)
    except ValueError:
        pass
    else:
        return "int"
    try:
        float(value)
    except ValueError:
        return "string"
    return "float"
