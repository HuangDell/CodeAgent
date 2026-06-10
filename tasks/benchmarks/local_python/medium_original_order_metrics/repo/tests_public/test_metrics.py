import pytest

from metrics import recent_event_counts


def test_counts_sorted_records_per_category():
    records = [
        {"timestamp": 1, "category": "a"},
        {"timestamp": 3, "category": "b"},
        {"timestamp": 4, "category": "a"},
    ]

    assert recent_event_counts(records, window_seconds=10) == [1, 1, 2]


def test_boundary_is_inclusive():
    records = [
        {"timestamp": 1, "category": "a"},
        {"timestamp": 6, "category": "a"},
    ]

    assert recent_event_counts(records, window_seconds=5) == [1, 2]


def test_negative_window_raises():
    with pytest.raises(ValueError):
        recent_event_counts([{"timestamp": 1, "category": "a"}], window_seconds=-1)
