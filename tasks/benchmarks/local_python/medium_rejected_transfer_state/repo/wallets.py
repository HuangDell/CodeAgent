from dataclasses import dataclass


@dataclass(frozen=True)
class OperationResult:
    balances: dict[str, int]
    rejected_ids: list[str]


def apply_operations(operations):
    balances = {}
    rejected_ids = []

    for operation in operations:
        op = operation["op"]
        if op == "deposit":
            account = operation["account"]
            balances[account] = balances.get(account, 0) + operation["amount"]
        elif op == "withdraw":
            account = operation["account"]
            amount = operation["amount"]
            if balances.get(account, 0) < amount:
                rejected_ids.append(operation["id"])
                balances[account] = 0
            else:
                balances[account] -= amount
        elif op == "send":
            source = operation["from"]
            target = operation["to"]
            amount = operation["amount"]
            if balances.get(source, 0) < amount:
                rejected_ids.append(operation["id"])
                balances[source] = 0
                balances[target] = 0
            else:
                balances[source] -= amount
                balances[target] = balances.get(target, 0) + amount

    return OperationResult(balances=balances, rejected_ids=rejected_ids)
