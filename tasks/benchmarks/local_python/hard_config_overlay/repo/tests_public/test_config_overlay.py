from config_loader import build_config


def test_deep_merges_nested_dictionaries():
    base = {
        "server": {"host": "127.0.0.1", "port": 8000},
        "logging": {"level": "INFO"},
    }
    override = {
        "server": {"port": 9000},
    }

    assert build_config([base, override]) == {
        "server": {"host": "127.0.0.1", "port": 9000},
        "logging": {"level": "INFO"},
    }


def test_later_layers_replace_lists():
    base = {"plugins": ["auth", "metrics"]}
    override = {"plugins": ["billing"]}

    assert build_config([base, override]) == {"plugins": ["billing"]}
