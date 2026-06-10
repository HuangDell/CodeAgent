import pytest

from scheduler import schedule_jobs


def test_same_resource_jobs_do_not_overlap():
    jobs = [
        {"id": "a", "duration": 5, "deps": [], "resource": "gpu"},
        {"id": "b", "duration": 2, "deps": [], "resource": "gpu"},
        {"id": "c", "duration": 1, "deps": ["a"], "resource": "cpu"},
    ]

    assert schedule_jobs(jobs) == {"a": 0, "b": 5, "c": 5}


def test_raises_for_cycle_or_missing_dependency():
    with pytest.raises(ValueError):
        schedule_jobs([
            {"id": "a", "duration": 1, "deps": ["b"], "resource": None},
            {"id": "b", "duration": 1, "deps": ["a"], "resource": None},
        ])

    with pytest.raises(ValueError):
        schedule_jobs([
            {"id": "a", "duration": 1, "deps": ["missing"], "resource": None},
        ])
