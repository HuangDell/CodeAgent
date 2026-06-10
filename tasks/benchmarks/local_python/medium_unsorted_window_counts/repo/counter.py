from collections import defaultdict, deque


def rolling_counts(events, window_seconds):
    if window_seconds < 0:
        raise ValueError("window_seconds must be nonnegative")

    queues = defaultdict(deque)
    counts = defaultdict(int)
    result = []

    for event in events:
        timestamp = event["timestamp"]
        kind = event["kind"]
        queue = queues[kind]
        while queue and timestamp - queue[0] >= window_seconds:
            queue.popleft()
            counts[kind] -= 1
        queue.append(timestamp)
        counts[kind] += 1
        result.append(counts[kind])

    return result
