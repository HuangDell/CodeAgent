import pytest

from stats_utils import moving_average


def test_window_of_one_returns_all_values_as_floats():
    assert moving_average([3, 6, 9], 1) == [3.0, 6.0, 9.0]


def test_returns_empty_list_when_window_is_too_large():
    assert moving_average([1, 2], 5) == []


def test_rejects_zero_window():
    with pytest.raises(ValueError):
        moving_average([1, 2], 0)
