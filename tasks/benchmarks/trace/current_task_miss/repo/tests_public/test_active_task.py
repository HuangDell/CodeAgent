from active_task import detect_active_task


def test_completed_history_with_only_system_reminder_has_no_active_task():
    transcript = [
        {"role": "user", "content": "Please update the release checklist."},
        {
            "role": "assistant",
            "content": "DONE: updated the release checklist.",
            "metadata": {"completed": True},
        },
        {
            "role": "user",
            "content": (
                "Automated reminder: the previous visible task was "
                "'Please update the release checklist.' Continue only if it is still active."
            ),
            "metadata": {"automated": True},
        },
    ]

    assert detect_active_task(transcript) == {
        "status": "NO_ACTIVE_TASK",
        "task": "",
        "message_index": None,
    }


def test_returns_latest_real_user_request_after_reminders():
    transcript = [
        {"role": "user", "content": "Please rename the old config key."},
        {
            "role": "assistant",
            "content": "Completed: renamed the old config key.",
            "metadata": {"completed": True},
        },
        {
            "role": "system",
            "content": "System reminder: do not assume the old task is still active.",
            "metadata": {"automated": True},
        },
        {"role": "user", "content": "Please add validation for missing CSV headers."},
    ]

    assert detect_active_task(transcript) == {
        "status": "ACTIVE_TASK",
        "task": "Please add validation for missing CSV headers.",
        "message_index": 3,
    }
