from events import ReplayResult
from ledger import replay_events


def test_replays_deposit_withdraw_and_transfer():
    events = [
        {"id": "e1", "type": "deposit", "account": "cash", "amount": 100},
        {"id": "e2", "type": "withdraw", "account": "cash", "amount": 30},
        {"id": "e3", "type": "transfer", "from": "cash", "to": "savings", "amount": 50},
    ]

    assert replay_events(events) == ReplayResult(
        balances={"cash": 20, "savings": 50},
        rejected_ids=[],
    )


def test_rejects_unknown_event_type():
    events = [
        {"id": "e1", "type": "deposit", "account": "cash", "amount": 10},
        {"id": "e2", "type": "bonus", "account": "cash", "amount": 5},
    ]

    assert replay_events(events) == ReplayResult(
        balances={"cash": 10},
        rejected_ids=["e2"],
    )


def test_rejects_withdrawal_that_would_go_negative():
    events = [
        {"id": "e1", "type": "withdraw", "account": "cash", "amount": 10},
    ]

    assert replay_events(events) == ReplayResult(
        balances={"cash": 0},
        rejected_ids=["e1"],
    )
