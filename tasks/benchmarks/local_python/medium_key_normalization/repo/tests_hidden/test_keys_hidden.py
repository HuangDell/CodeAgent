from keys import normalize_key


def test_dot_preserves_token_boundary():
    assert normalize_key("database.host") == "database_host"


def test_version_number_parts_stay_separate():
    assert normalize_key("TLS 1.3 Enabled") == "tls_1_3_enabled"


def test_only_separators_returns_empty_string():
    assert normalize_key("---...___") == ""
