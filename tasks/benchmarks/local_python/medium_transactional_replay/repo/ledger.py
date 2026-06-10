from dataclasses import dataclass


@dataclass(frozen=True)
class ReplayResult:
    balances: dict[str, int]
    rejected_ids: list[str]


def replay_entries(entries):
    balances = {}
    rejected_ids = []

    for entry in entries:
        entry_type = entry["type"]
        if entry_type == "credit":
            account = entry["account"]
            balances[account] = balances.get(account, 0) + entry["amount"]
        elif entry_type == "debit":
            account = entry["account"]
            balances[account] = balances.get(account, 0) - entry["amount"]
        elif entry_type == "transfer":
            source = entry["from"]
            target = entry["to"]
            amount = entry["amount"]
            balances[source] = balances.get(source, 0) - amount
            balances[target] = balances.get(target, 0) + amount

    return ReplayResult(balances=balances, rejected_ids=rejected_ids)
