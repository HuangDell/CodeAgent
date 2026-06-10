from csv_types import infer_column_types


def test_ignores_blank_values_when_inferring():
    rows = [
        {"active": "", "score": "1"},
        {"active": "YES", "score": "2.5"},
        {"active": "no", "score": ""},
    ]

    assert infer_column_types(rows) == {"active": "bool", "score": "float"}


def test_handles_columns_missing_from_first_row():
    rows = [
        {"id": "1"},
        {"id": "2", "ratio": "3.14"},
        {"id": "3", "ratio": "2.0"},
    ]

    assert infer_column_types(rows) == {"id": "int", "ratio": "float"}
