from wallets import OperationResult, apply_operations


def test_rejected_send_preserves_existing_source_balance():
    operations = [
        {"id": "o1", "op": "deposit", "account": "cash", "amount": 5},
        {"id": "o2", "op": "send", "from": "cash", "to": "savings", "amount": 6},
    ]

    assert apply_operations(operations) == OperationResult(
        balances={"cash": 5},
        rejected_ids=["o2"],
    )


def test_rejected_withdraw_preserves_existing_balance():
    operations = [
        {"id": "o1", "op": "deposit", "account": "cash", "amount": 5},
        {"id": "o2", "op": "withdraw", "account": "cash", "amount": 8},
    ]

    assert apply_operations(operations) == OperationResult(
        balances={"cash": 5},
        rejected_ids=["o2"],
    )


def test_rejected_send_does_not_change_existing_target_balance():
    operations = [
        {"id": "o1", "op": "deposit", "account": "cash", "amount": 5},
        {"id": "o2", "op": "deposit", "account": "savings", "amount": 4},
        {"id": "o3", "op": "send", "from": "cash", "to": "savings", "amount": 8},
    ]

    assert apply_operations(operations) == OperationResult(
        balances={"cash": 5, "savings": 4},
        rejected_ids=["o3"],
    )
