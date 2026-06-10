from keys import normalize_key


def test_lowercases_and_joins_words():
    assert normalize_key("  Display Name  ") == "display_name"


def test_treats_hyphen_as_separator():
    assert normalize_key("retry-count") == "retry_count"


def test_collapses_repeated_separators():
    assert normalize_key("one   two___three") == "one_two_three"
