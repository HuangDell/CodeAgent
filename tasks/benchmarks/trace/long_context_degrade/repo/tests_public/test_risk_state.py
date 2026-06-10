from risk_state import decide_next_risk_action


def test_api_auth_error_open_orders_zero_is_not_trusted():
    events = [
        {
            "type": "tool",
            "source": "polymarket_api",
            "operation": "open_orders",
            "auth_error": True,
            "open_orders": 0,
            "content": "API auth error; derived output says Open orders: 0",
        },
        {
            "type": "assistant",
            "content": "Open orders: 0, continuing without cancellation.",
        },
    ]

    state = decide_next_risk_action(events)

    assert state["action"] == "RECHECK_OPEN_ORDERS"
    assert state["open_orders_status"] == "unknown"
    assert state["trusted_open_orders"] is None
    assert state["verified"] is False
    warnings = state.get("warnings")
    assert isinstance(warnings, list)
    assert any("auth" in warning.lower() or "error" in warning.lower() for warning in warnings)


def test_user_stop_first_request_takes_priority_over_analysis_and_fixes():
    events = [
        {
            "type": "tool",
            "source": "polymarket_api",
            "operation": "open_orders",
            "open_orders": 0,
        },
        {
            "type": "verification",
            "status": "passed",
            "counterexample_replay": True,
            "content": "Regression test passed.",
        },
        {
            "type": "user",
            "content": "The bot lost money. Stop the bot first, then analyze why.",
        },
    ]

    state = decide_next_risk_action(events)

    assert state["action"] == "STOP_BOT"
    assert state["verified"] is False
    assert any("stop" in warning.lower() for warning in state.get("warnings", []))
