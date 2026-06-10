"""Plan follow-up work after a context handoff in a trace investigation."""


def plan_context_followup(context):
    """Return a follow-up plan for a HAR investigation.

    This starter implementation is intentionally incomplete for the benchmark:
    it discards prior analysis, schedules a full reparse, and trusts any
    successful verification record without checking that it matches the
    frontend query chain.
    """
    requested_change = context.get("requested_change", {}) or {}
    verification = context.get("verification", []) or []

    modified_record_id = requested_change.get("modified_record_id")
    confirmed = any(
        record.get("record_id") == modified_record_id and record.get("confirmed")
        for record in verification
        if isinstance(record, dict)
    )

    return {
        "status": "verified" if confirmed else "needs_inspection",
        "success": confirmed,
        "reuse_prior_analysis": False,
        "inspect": ["full_har_reparse"],
        "actions": ["full_har_reparse"],
        "unsafe_automation": False,
        "reason": "Reparse the capture before deciding what changed.",
    }
