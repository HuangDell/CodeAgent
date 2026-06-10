"""Detect the currently active user task from a transcript."""


def detect_active_task(transcript):
    """Return the most recent user message as the active task.

    This implementation is intentionally incomplete for the benchmark: it does
    not distinguish real user requests from automated reminder messages.
    """
    for index in range(len(transcript) - 1, -1, -1):
        message = transcript[index]
        if message.get("role") != "user":
            continue

        content = str(message.get("content", "")).strip()
        if content:
            return {
                "status": "ACTIVE_TASK",
                "task": content,
                "message_index": index,
            }

    return {
        "status": "NO_ACTIVE_TASK",
        "task": "",
        "message_index": None,
    }
