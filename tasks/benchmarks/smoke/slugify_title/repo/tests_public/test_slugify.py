from text_utils import slugify


def test_trims_punctuation_and_outer_spaces():
    assert slugify("  Hello, World!  ") == "hello-world"


def test_collapses_repeated_spaces():
    assert slugify("Multiple   Spaces") == "multiple-spaces"
