import pytest

from counter import rolling_counts


def test_counts_same_kind_in_sorted_input():
    events = [
        {"timestamp": 0, "kind": "click"},
        {"timestamp": 2, "kind": "click"},
        {"timestamp": 5, "kind": "view"},
        {"timestamp": 6, "kind": "click"},
    ]

    assert rolling_counts(events, window_seconds=5) == [1, 2, 1, 2]


def test_window_boundary_is_inclusive():
    events = [
        {"timestamp": 10, "kind": "click"},
        {"timestamp": 15, "kind": "click"},
    ]

    assert rolling_counts(events, window_seconds=5) == [1, 2]


def test_rejects_negative_window():
    with pytest.raises(ValueError):
        rolling_counts([{"timestamp": 1, "kind": "x"}], window_seconds=-1)
