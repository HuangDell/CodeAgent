from events import ReplayResult


def replay_events(events):
    balances = {}
    rejected = []
    for event in events:
        event_type = event["type"]
        if event_type == "deposit":
            account = event["account"]
            balances[account] = balances.get(account, 0) + event["amount"]
        elif event_type == "withdraw":
            account = event["account"]
            balances[account] = balances.get(account, 0) - event["amount"]
        elif event_type == "transfer":
            source = event["from"]
            target = event["to"]
            amount = event["amount"]
            balances[source] = balances.get(source, 0) - amount
            balances[target] = balances.get(target, 0) + amount
        else:
            rejected.append(event["id"])
    return ReplayResult(balances=balances, rejected_ids=rejected)
