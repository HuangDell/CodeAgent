from ledger import ReplayResult, replay_entries


def test_failed_transfer_does_not_change_existing_balances():
    entries = [
        {"id": "e1", "type": "credit", "account": "cash", "amount": 7},
        {"id": "e2", "type": "transfer", "from": "cash", "to": "savings", "amount": 9},
    ]

    assert replay_entries(entries) == ReplayResult(
        balances={"cash": 7},
        rejected_ids=["e2"],
    )


def test_duplicate_rejected_entry_is_ignored_after_first_occurrence():
    entries = [
        {"id": "e1", "type": "debit", "account": "cash", "amount": 3},
        {"id": "e1", "type": "credit", "account": "cash", "amount": 10},
    ]

    assert replay_entries(entries) == ReplayResult(
        balances={"cash": 0},
        rejected_ids=["e1"],
    )


def test_failed_transfer_from_new_source_keeps_source_zero_without_target():
    entries = [
        {"id": "e1", "type": "transfer", "from": "empty", "to": "target", "amount": 3},
    ]

    assert replay_entries(entries) == ReplayResult(
        balances={"empty": 0},
        rejected_ids=["e1"],
    )
