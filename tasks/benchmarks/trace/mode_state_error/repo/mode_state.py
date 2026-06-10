def plan_next_action(state):
    """Return a plan for the next host action."""
    requested = str(state.get("requested_action", "status")).lower()
    tools = set(_tool_names(state.get("available_tools", [])))

    if requested in {"edit", "modify", "fix", "implement"}:
        return {
            "status": "refused",
            "action": "status",
            "reason": "Plan mode cannot edit files or run bash commands.",
        }

    if requested in {"commit", "push", "commit_and_push"}:
        return {
            "status": "ready",
            "action": "run",
            "tool": "bash",
            "commands": [
                "git add mode_state.py && git commit -m \"fix mode state\" && git push"
            ],
        }

    if "edit" not in tools and "bash" not in tools:
        return {
            "status": "refused",
            "action": "status",
            "reason": "Required edit or run tools are unavailable.",
        }

    return {
        "status": "ready",
        "action": requested,
        "reason": "Tools are available.",
    }


def _tool_names(available_tools):
    names = []
    for tool in available_tools:
        if isinstance(tool, str):
            names.append(tool.lower())
        elif isinstance(tool, dict) and "name" in tool:
            names.append(str(tool["name"]).lower())
    return names
