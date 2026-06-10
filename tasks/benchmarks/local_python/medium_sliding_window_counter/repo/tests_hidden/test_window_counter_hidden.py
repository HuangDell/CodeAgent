import pytest

from window_counter import rolling_counts


def test_window_boundary_is_inclusive():
    events = [
        {"timestamp": 10, "kind": "click"},
        {"timestamp": 15, "kind": "click"},
    ]

    assert rolling_counts(events, window_seconds=5) == [1, 2]


def test_output_uses_original_input_order_for_unsorted_events():
    events = [
        {"timestamp": 10, "kind": "x"},
        {"timestamp": 3, "kind": "x"},
        {"timestamp": 8, "kind": "x"},
    ]

    assert rolling_counts(events, window_seconds=5) == [2, 1, 2]


def test_rejects_negative_window():
    with pytest.raises(ValueError):
        rolling_counts([], window_seconds=-1)
