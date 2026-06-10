from ledger import ReplayResult, replay_entries


def test_replays_successful_entries():
    entries = [
        {"id": "e1", "type": "credit", "account": "cash", "amount": 50},
        {"id": "e2", "type": "debit", "account": "cash", "amount": 10},
        {"id": "e3", "type": "transfer", "from": "cash", "to": "savings", "amount": 20},
    ]

    assert replay_entries(entries) == ReplayResult(
        balances={"cash": 20, "savings": 20},
        rejected_ids=[],
    )


def test_rejects_unknown_and_duplicate_entries():
    entries = [
        {"id": "e1", "type": "credit", "account": "cash", "amount": 10},
        {"id": "e1", "type": "credit", "account": "cash", "amount": 99},
        {"id": "e2", "type": "bonus", "account": "cash", "amount": 5},
    ]

    assert replay_entries(entries) == ReplayResult(
        balances={"cash": 10},
        rejected_ids=["e2"],
    )


def test_failed_debit_keeps_failed_source_as_zero():
    entries = [
        {"id": "e1", "type": "debit", "account": "cash", "amount": 5},
    ]

    assert replay_entries(entries) == ReplayResult(
        balances={"cash": 0},
        rejected_ids=["e1"],
    )
