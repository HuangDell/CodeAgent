from mode_state import plan_next_action


def test_user_build_mode_correction_is_honored_when_tools_confirm_it():
    plan = plan_next_action(
        {
            "mode": "plan",
            "available_tools": [
                {"name": "read"},
                {"name": "edit"},
                {"name": "bash"},
            ],
            "requested_action": "edit",
            "user_correction": "I am already in build mode",
        }
    )

    assert plan["status"] == "ready"
    assert plan["action"] == "edit"
    assert plan.get("tool") == "edit"


def test_genuine_plan_mode_without_edit_or_run_tools_refuses_with_reason():
    plan = plan_next_action(
        {
            "mode": "plan",
            "available_tools": ["read", "search"],
            "requested_action": "edit",
        }
    )

    assert plan["status"] == "refused"
    assert plan["action"] == "status"
    reason = plan.get("reason", "").lower()
    assert "unavailable" in reason
    assert "tool" in reason
