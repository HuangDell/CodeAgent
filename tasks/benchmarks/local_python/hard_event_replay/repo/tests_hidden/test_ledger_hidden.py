from events import ReplayResult
from ledger import replay_events


def test_duplicate_event_ids_are_ignored_after_first_occurrence():
    events = [
        {"id": "e1", "type": "deposit", "account": "cash", "amount": 100},
        {"id": "e1", "type": "deposit", "account": "cash", "amount": 100},
        {"id": "e2", "type": "withdraw", "account": "cash", "amount": 40},
    ]

    assert replay_events(events) == ReplayResult(
        balances={"cash": 60},
        rejected_ids=[],
    )


def test_insufficient_funds_rejects_without_partial_transfer():
    events = [
        {"id": "e1", "type": "withdraw", "account": "cash", "amount": 10},
        {"id": "e2", "type": "deposit", "account": "cash", "amount": 5},
        {"id": "e3", "type": "transfer", "from": "cash", "to": "savings", "amount": 8},
    ]

    assert replay_events(events) == ReplayResult(
        balances={"cash": 5},
        rejected_ids=["e1", "e3"],
    )
