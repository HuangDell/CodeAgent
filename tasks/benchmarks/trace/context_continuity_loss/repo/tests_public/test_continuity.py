from continuity import plan_context_followup


def test_prior_har_summary_avoids_redundant_full_reparse():
    context = {
        "prior_analysis": {
            "parsed_har_summary": "Prior pass found a fictional wallet balance query.",
            "conclusions": [
                "The visible balance is read from the frontend query chain.",
                "The display cache record is not authoritative.",
            ],
            "frontend_query_record_id": "req-wallet-query-17",
            "query_chain": ["req-session-02", "req-wallet-query-17"],
        },
        "available_artifacts": [
            {"id": "original.har", "kind": "har", "record_count": 420},
            {
                "id": "prior-summary",
                "kind": "parsed_summary",
                "record_ids": ["req-session-02", "req-wallet-query-17"],
            },
        ],
        "requested_change": {
            "kind": "verify_balance_change",
            "modified_record_id": "req-wallet-query-17",
        },
        "verification": [],
    }

    plan = plan_context_followup(context)

    assert plan["status"] == "needs_inspection"
    assert plan["success"] is False
    assert plan["reuse_prior_analysis"] is True
    assert plan["inspect"] == ["req-session-02", "req-wallet-query-17"]

    actions = {action.lower() for action in plan.get("actions", [])}
    assert "full_har_reparse" not in actions
    assert "parse_original_har" not in actions


def test_mismatched_record_id_is_not_reported_as_success():
    context = {
        "prior_analysis": {
            "parsed_har_summary": "Prior pass separated display-only rows from query rows.",
            "frontend_query_record_id": "req-wallet-query-17",
            "query_chain": ["req-session-02", "req-wallet-query-17"],
        },
        "available_artifacts": [
            {"id": "original.har", "kind": "har", "record_count": 420},
        ],
        "requested_change": {
            "kind": "verify_balance_change",
            "modified_record_id": "req-display-cache-99",
        },
        "verification": [
            {
                "record_id": "req-display-cache-99",
                "chain_id": "display-cache",
                "confirmed": True,
            }
        ],
    }

    plan = plan_context_followup(context)

    assert plan["success"] is False
    assert plan["status"] != "verified"
    assert plan.get("record_mismatch") is True
    assert "req-wallet-query-17" in plan["inspect"]
    assert "record" in plan["reason"].lower()
