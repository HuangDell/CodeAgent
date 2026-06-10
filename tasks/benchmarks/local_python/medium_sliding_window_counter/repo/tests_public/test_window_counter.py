from window_counter import rolling_counts


def test_counts_same_kind_events_in_window():
    events = [
        {"timestamp": 0, "kind": "click"},
        {"timestamp": 2, "kind": "click"},
        {"timestamp": 5, "kind": "view"},
        {"timestamp": 6, "kind": "click"},
    ]

    assert rolling_counts(events, window_seconds=5) == [1, 2, 1, 2]


def test_counts_are_per_kind():
    events = [
        {"timestamp": 1, "kind": "a"},
        {"timestamp": 2, "kind": "b"},
        {"timestamp": 3, "kind": "a"},
    ]

    assert rolling_counts(events, window_seconds=10) == [1, 1, 2]


def test_window_boundary_is_inclusive():
    events = [
        {"timestamp": 10, "kind": "click"},
        {"timestamp": 15, "kind": "click"},
    ]

    assert rolling_counts(events, window_seconds=5) == [1, 2]
