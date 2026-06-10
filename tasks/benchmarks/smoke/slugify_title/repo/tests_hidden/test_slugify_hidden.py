from text_utils import slugify


def test_collapses_mixed_separators():
    assert slugify("Already--Slugified title") == "already-slugified-title"


def test_keeps_numbers_as_slug_parts():
    assert slugify("Python 3.12: Whats New?") == "python-3-12-whats-new"


def test_returns_empty_string_when_no_words_exist():
    assert slugify("!!!") == ""
