from dispatcher import Dispatch, Dispatcher


def test_exact_pattern_wins_over_earlier_dynamic_pattern():
    dispatcher = Dispatcher()
    dispatcher.add("GET", "/teams/<team_id>", "team_detail")
    dispatcher.add("GET", "/teams/current", "current_team")

    assert dispatcher.dispatch("GET", "/teams/current") == Dispatch("current_team", {})


def test_exact_pattern_wins_after_query_is_removed():
    dispatcher = Dispatcher()
    dispatcher.add("GET", "/docs/<slug>", "doc_detail")
    dispatcher.add("GET", "/docs/index", "doc_index")

    assert dispatcher.dispatch("GET", "/docs/index?draft=1") == Dispatch("doc_index", {})


def test_dynamic_pattern_strips_query_string_before_params():
    dispatcher = Dispatcher()
    dispatcher.add("GET", "/teams/<team_id>", "team_detail")

    assert dispatcher.dispatch("GET", "/teams/t1?include=members") == Dispatch("team_detail", {"team_id": "t1"})
