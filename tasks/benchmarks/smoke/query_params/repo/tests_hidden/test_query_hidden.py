from query import parse_query


def test_preserves_repeated_keys_in_order():
    assert parse_query("tag=python&tag=pytest&encoded=a%2Fb") == {
        "tag": ["python", "pytest"],
        "encoded": ["a/b"],
    }


def test_treats_key_without_equals_as_blank_value():
    assert parse_query("flag&x=1&&x=2") == {"flag": [""], "x": ["1", "2"]}
