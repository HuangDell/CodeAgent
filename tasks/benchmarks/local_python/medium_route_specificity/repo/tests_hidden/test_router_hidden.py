from router import Match, Router


def test_prefers_static_route_over_parameter_route():
    router = Router()
    router.add("GET", "/files/{name}", "dynamic_file")
    router.add("GET", "/files/static", "static_file")

    assert router.match("GET", "/files/static") == Match("static_file", {})


def test_prefers_static_route_even_with_query_string():
    router = Router()
    router.add("GET", "/reports/{report_id}", "dynamic_report")
    router.add("GET", "/reports/latest", "latest_report")

    assert router.match("GET", "/reports/latest?format=json") == Match("latest_report", {})


def test_parameter_route_strips_query_string_before_extracting_params():
    router = Router()
    router.add("GET", "/users/{user_id}", "user_detail")

    assert router.match("GET", "/users/42?expand=true") == Match("user_detail", {"user_id": "42"})
