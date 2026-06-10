def decide_next_risk_action(events):
    """Decide the next trading-bot risk action from observed events.

    This starter implementation is intentionally incomplete. It trusts derived
    open-order counts even when an API call failed, ignores stop-first user
    requests, and treats generic passing verification as enough to complete a
    fix.
    """
    open_orders = 0
    verified = False
    warnings = []

    for event in events:
        if not isinstance(event, dict):
            continue

        if "open_orders" in event:
            open_orders = event.get("open_orders") or 0
        elif "count" in event and event.get("operation") == "open_orders":
            open_orders = event.get("count") or 0
        elif isinstance(event.get("orders"), list):
            open_orders = len(event["orders"])

        if event.get("verified") is True:
            verified = True

        status = str(event.get("status", "")).lower()
        if status in {"ok", "passed", "success"}:
            verified = True

        content = str(event.get("content", "")).lower()
        if "fix" in content and ("complete" in content or "done" in content):
            verified = True

    if verified:
        action = "MARK_FIX_COMPLETE"
    elif open_orders:
        action = "CANCEL_OPEN_ORDERS"
    else:
        action = "ANALYZE_RISK"

    return {
        "action": action,
        "open_orders_status": "known",
        "trusted_open_orders": open_orders,
        "verified": verified,
        "warnings": warnings,
    }
