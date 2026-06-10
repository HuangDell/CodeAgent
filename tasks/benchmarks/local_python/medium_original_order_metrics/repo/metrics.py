from collections import defaultdict, deque


def recent_event_counts(records, window_seconds):
    if window_seconds < 0:
        raise ValueError("window_seconds must be nonnegative")

    ordered = sorted(records, key=lambda record: record["timestamp"])
    queues = defaultdict(deque)
    totals = defaultdict(int)
    result = []

    for record in ordered:
        timestamp = record["timestamp"]
        category = record["category"]
        queue = queues[category]
        while queue and timestamp - queue[0] >= window_seconds:
            queue.popleft()
            totals[category] -= 1
        queue.append(timestamp)
        totals[category] += 1
        result.append(totals[category])

    return result
