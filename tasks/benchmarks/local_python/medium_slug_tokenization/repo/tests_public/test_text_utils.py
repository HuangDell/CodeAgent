from text_utils import slugify_title


def test_lowercases_and_collapses_spaces():
    assert slugify_title("  Multiple   Words  ") == "multiple-words"


def test_treats_common_punctuation_as_separator():
    assert slugify_title("Clean/Title") == "clean-title"


def test_trims_outer_separators():
    assert slugify_title("!!! Hello World !!!") == "hello-world"
