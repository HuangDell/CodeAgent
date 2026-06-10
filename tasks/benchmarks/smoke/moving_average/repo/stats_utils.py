def moving_average(values, window):
    """Return moving averages for the given window size."""
    if window < 1:
        raise ValueError("window must be at least 1")

    averages = []
    for index in range(len(values) - window):
        chunk = values[index : index + window]
        averages.append(sum(chunk) / window)
    return averages
