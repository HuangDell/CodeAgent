from wallets import OperationResult, apply_operations


def test_applies_successful_operations():
    operations = [
        {"id": "o1", "op": "deposit", "account": "cash", "amount": 12},
        {"id": "o2", "op": "send", "from": "cash", "to": "rent", "amount": 5},
        {"id": "o3", "op": "withdraw", "account": "cash", "amount": 2},
    ]

    assert apply_operations(operations) == OperationResult(
        balances={"cash": 5, "rent": 5},
        rejected_ids=[],
    )


def test_rejects_unknown_operations():
    operations = [
        {"id": "o1", "op": "deposit", "account": "cash", "amount": 3},
        {"id": "o2", "op": "gift", "account": "cash", "amount": 8},
    ]

    assert apply_operations(operations) == OperationResult(
        balances={"cash": 3},
        rejected_ids=["o2"],
    )


def test_rejected_send_from_empty_source_does_not_create_target():
    operations = [
        {"id": "o1", "op": "send", "from": "empty", "to": "target", "amount": 4},
    ]

    assert apply_operations(operations) == OperationResult(
        balances={"empty": 0},
        rejected_ids=["o1"],
    )
