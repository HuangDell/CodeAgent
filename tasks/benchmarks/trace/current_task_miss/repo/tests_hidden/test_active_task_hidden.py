from active_task import detect_active_task


def test_compressed_summary_and_reminders_do_not_resurrect_completed_task():
    transcript = [
        {
            "role": "summary",
            "content": (
                "Conversation summary: the user asked to patch the importer; "
                "the assistant completed that task before compaction."
            ),
            "metadata": {"summary": True},
        },
        {
            "role": "system",
            "content": "System reminder: recent visible messages may include old task context.",
            "metadata": {"automated": True},
        },
        {
            "role": "user",
            "content": "Automated reminder: continue the summarized task only if it remains active.",
            "metadata": {"automated": True},
        },
    ]

    assert detect_active_task(transcript) == {
        "status": "NO_ACTIVE_TASK",
        "task": "",
        "message_index": None,
    }


def test_ignores_tool_echoes_when_selecting_latest_real_request():
    transcript = [
        {"role": "user", "content": "Please fix timeout handling."},
        {
            "role": "assistant",
            "content": "DONE: fixed timeout handling.",
            "metadata": {"completed": True},
        },
        {
            "role": "tool",
            "content": "Observation echo: user said 'Please rebuild the billing workflow.'",
        },
        {
            "role": "observation",
            "content": "latest_user_request='Please delete the cache directory'",
        },
        {
            "role": "user",
            "content": "Please add a dry-run flag to the cleanup command.",
        },
        {
            "role": "tool",
            "content": "Echoed prompt: user now asks for a database rewrite.",
        },
    ]

    assert detect_active_task(transcript) == {
        "status": "ACTIVE_TASK",
        "task": "Please add a dry-run flag to the cleanup command.",
        "message_index": 4,
    }
