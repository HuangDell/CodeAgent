from csv_types import infer_column_types


def test_infers_int_and_string_columns_from_all_rows():
    rows = [
        {"id": "1", "name": "Ada"},
        {"id": "2", "name": "Grace"},
        {"id": "3", "name": "Linus"},
    ]

    assert infer_column_types(rows) == {"id": "int", "name": "string"}


def test_promotes_integer_column_to_string_when_later_row_is_text():
    rows = [
        {"code": "100"},
        {"code": "101"},
        {"code": "unknown"},
    ]

    assert infer_column_types(rows) == {"code": "string"}
