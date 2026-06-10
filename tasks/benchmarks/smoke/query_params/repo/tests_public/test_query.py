from query import parse_query


def test_returns_values_as_lists():
    assert parse_query("a=1&b=2") == {"a": ["1"], "b": ["2"]}


def test_accepts_question_mark_and_decodes_plus():
    assert parse_query("?name=Ada+Lovelace&empty=") == {
        "name": ["Ada Lovelace"],
        "empty": [""],
    }
