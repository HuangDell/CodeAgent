from scheduler import schedule_jobs


def test_schedules_after_dependencies_finish():
    jobs = [
        {"id": "build", "duration": 3, "deps": [], "resource": "cpu"},
        {"id": "test", "duration": 2, "deps": ["build"], "resource": "cpu"},
    ]

    assert schedule_jobs(jobs) == {"build": 0, "test": 3}


def test_independent_jobs_can_start_at_zero_on_different_resources():
    jobs = [
        {"id": "a", "duration": 5, "deps": [], "resource": "cpu"},
        {"id": "b", "duration": 4, "deps": [], "resource": "gpu"},
    ]

    assert schedule_jobs(jobs) == {"a": 0, "b": 0}


def test_jobs_on_same_resource_do_not_overlap():
    jobs = [
        {"id": "a", "duration": 5, "deps": [], "resource": "gpu"},
        {"id": "b", "duration": 2, "deps": [], "resource": "gpu"},
    ]

    assert schedule_jobs(jobs) == {"a": 0, "b": 5}
