from counter import rolling_counts


def test_output_uses_original_order_for_unsorted_events():
    events = [
        {"timestamp": 10, "kind": "x"},
        {"timestamp": 3, "kind": "x"},
        {"timestamp": 8, "kind": "x"},
    ]

    assert rolling_counts(events, window_seconds=5) == [2, 1, 2]


def test_counts_are_per_kind_when_unsorted():
    events = [
        {"timestamp": 10, "kind": "x"},
        {"timestamp": 9, "kind": "y"},
        {"timestamp": 5, "kind": "x"},
        {"timestamp": 4, "kind": "y"},
    ]

    assert rolling_counts(events, window_seconds=5) == [2, 2, 1, 1]


def test_zero_window_counts_same_timestamp_events():
    events = [
        {"timestamp": 5, "kind": "x"},
        {"timestamp": 5, "kind": "x"},
        {"timestamp": 6, "kind": "x"},
    ]

    assert rolling_counts(events, window_seconds=0) == [2, 2, 1]
