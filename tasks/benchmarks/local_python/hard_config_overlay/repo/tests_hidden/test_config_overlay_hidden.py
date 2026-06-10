from config_loader import build_config


def test_none_in_later_layer_deletes_key():
    base = {"cache": {"enabled": True, "ttl": 30}, "debug": False}
    override = {"cache": {"ttl": None}}

    assert build_config([base, override]) == {"cache": {"enabled": True}, "debug": False}


def test_env_overrides_dotted_path_and_coerces_existing_type():
    base = {"server": {"port": 8000}, "features": {"preview": False}, "ratio": 0.5}
    env = {"server.port": "9001", "features.preview": "true", "ratio": "0.75"}

    assert build_config([base], env=env) == {
        "server": {"port": 9001},
        "features": {"preview": True},
        "ratio": 0.75,
    }
