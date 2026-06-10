from merge_utils import deep_merge


def build_config(layers, env=None):
    """Build a config dictionary from layers and dotted env overrides."""
    config = {}
    for layer in layers:
        config = deep_merge(config, layer)
    for dotted_key, value in (env or {}).items():
        config[dotted_key] = value
    return config
