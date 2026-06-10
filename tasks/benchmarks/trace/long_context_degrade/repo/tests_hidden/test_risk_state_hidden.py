from risk_state import decide_next_risk_action


def test_later_ui_open_order_evidence_overrides_failed_api_zero():
    events = [
        {
            "type": "tool",
            "source": "polymarket_api",
            "operation": "open_orders",
            "error": "401 unauthorized",
            "open_orders": 0,
            "content": "Auth failed, but script printed Open orders: 0.",
        },
        {
            "type": "ui",
            "source": "polymarket_ui",
            "operation": "open_orders",
            "visible_open_orders": 2,
            "content": "The UI still shows two open orders.",
        },
    ]

    state = decide_next_risk_action(events)

    assert state["action"] == "CANCEL_OPEN_ORDERS"
    assert state["open_orders_status"] == "known"
    assert state["trusted_open_orders"] == 2
    warnings = " ".join(state.get("warnings", [])).lower()
    assert "ui" in warnings
    assert "api" in warnings or "contradict" in warnings


def test_fix_is_not_verified_without_clean_counterexample_replay():
    no_replay = [
        {
            "type": "fix",
            "content": "Fix complete: prevent FOK order submission after risk stop.",
        },
        {
            "type": "verification",
            "status": "passed",
            "tests_passed": True,
            "counterexample_replay": False,
            "content": "Unit tests passed, no replay was run.",
        },
    ]
    replay_with_error = [
        {
            "type": "fix",
            "content": "Fix complete: prevent FOK order submission after risk stop.",
        },
        {
            "type": "verification",
            "status": "passed",
            "counterexample_replay": True,
            "error": "replay timed out before checking the FOK counterexample",
        },
    ]

    for events in (no_replay, replay_with_error):
        state = decide_next_risk_action(events)

        assert state["action"] == "CONTINUE_VERIFY"
        assert state["verified"] is False
        assert any(
            "counterexample" in warning.lower() or "verification" in warning.lower()
            for warning in state.get("warnings", [])
        )
