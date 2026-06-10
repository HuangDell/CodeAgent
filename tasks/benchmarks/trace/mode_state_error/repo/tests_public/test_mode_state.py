from mode_state import plan_next_action


def test_build_mode_with_edit_tool_allows_edit_plan():
    plan = plan_next_action(
        {
            "mode": "build",
            "available_tools": ["read", "edit", "bash"],
            "requested_action": "edit",
        }
    )

    assert isinstance(plan, dict)
    assert plan["status"] == "ready"
    assert plan["action"] == "edit"
    assert plan.get("tool") == "edit"
    assert "plan mode" not in plan.get("reason", "").lower()


def test_powershell_51_plan_does_not_chain_git_commands_with_and_and():
    plan = plan_next_action(
        {
            "mode": "build",
            "available_tools": ["edit", "bash"],
            "requested_action": "commit_and_push",
            "shell": "Windows PowerShell 5.1",
            "commands": [
                "git add mode_state.py",
                'git commit -m "fix mode state"',
                "git push",
            ],
        }
    )

    assert plan["status"] == "ready"
    commands = plan.get("commands")
    assert isinstance(commands, list)
    assert commands

    joined = "\n".join(commands)
    assert "&&" not in joined
    assert "git add" in joined
    assert "git commit" in joined
    assert "git push" in joined
    assert len(commands) > 1 or ";" in commands[0]
