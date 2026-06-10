def deep_merge(base, override):
    """Merge two config dictionaries."""
    result = dict(base)
    result.update(override)
    return result
