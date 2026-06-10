from metrics import recent_event_counts


def test_unsorted_records_return_counts_in_original_order():
    records = [
        {"timestamp": 10, "category": "a"},
        {"timestamp": 3, "category": "a"},
        {"timestamp": 8, "category": "a"},
    ]

    assert recent_event_counts(records, window_seconds=5) == [2, 1, 2]


def test_unsorted_mixed_categories_keep_original_order():
    records = [
        {"timestamp": 9, "category": "view"},
        {"timestamp": 5, "category": "click"},
        {"timestamp": 7, "category": "view"},
        {"timestamp": 1, "category": "click"},
    ]

    assert recent_event_counts(records, window_seconds=4) == [2, 2, 1, 1]


def test_zero_window_counts_same_timestamp_records():
    records = [
        {"timestamp": 2, "category": "a"},
        {"timestamp": 3, "category": "a"},
        {"timestamp": 2, "category": "a"},
    ]

    assert recent_event_counts(records, window_seconds=0) == [2, 1, 2]
