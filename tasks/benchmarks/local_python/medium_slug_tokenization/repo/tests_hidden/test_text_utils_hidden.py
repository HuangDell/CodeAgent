from text_utils import slugify_title


def test_collapses_mixed_separators():
    assert slugify_title("Already--Slugified title") == "already-slugified-title"


def test_keeps_numbers_as_separate_slug_parts():
    assert slugify_title("Python 3.12: Whats New?") == "python-3-12-whats-new"


def test_only_separators_returns_empty_string():
    assert slugify_title("--- !!! ...") == ""
