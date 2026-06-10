from router import Match, Router


def test_ignores_query_string():
    router = Router()
    router.add("GET", "/search", "search")

    assert router.match("GET", "/search?q=python&page=2") == Match("search", {})


def test_prefers_static_route_over_parameter_route():
    router = Router()
    router.add("GET", "/files/{name}", "dynamic_file")
    router.add("GET", "/files/static", "static_file")

    assert router.match("GET", "/files/static") == Match("static_file", {})
