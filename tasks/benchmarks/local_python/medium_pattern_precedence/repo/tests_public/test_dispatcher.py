from dispatcher import Dispatch, Dispatcher


def test_dispatches_static_route_and_method():
    dispatcher = Dispatcher()
    dispatcher.add("GET", "/status", "status")
    dispatcher.add("POST", "/status", "update_status")

    assert dispatcher.dispatch("GET", "/status") == Dispatch("status", {})
    assert dispatcher.dispatch("DELETE", "/status") is None


def test_extracts_dynamic_segments():
    dispatcher = Dispatcher()
    dispatcher.add("GET", "/teams/<team_id>/members/<member_id>", "member")

    assert dispatcher.dispatch("GET", "/teams/t1/members/m2") == Dispatch(
        "member",
        {"team_id": "t1", "member_id": "m2"},
    )


def test_ignores_query_string():
    dispatcher = Dispatcher()
    dispatcher.add("GET", "/search", "search")

    assert dispatcher.dispatch("GET", "/search?q=books") == Dispatch("search", {})
