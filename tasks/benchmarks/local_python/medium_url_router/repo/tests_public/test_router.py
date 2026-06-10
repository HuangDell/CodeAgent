from router import Match, Router


def test_matches_static_route_by_method():
    router = Router()
    router.add("GET", "/health", "health_check")
    router.add("POST", "/health", "update_health")

    assert router.match("GET", "/health") == Match("health_check", {})
    assert router.match("DELETE", "/health") is None


def test_extracts_path_parameters():
    router = Router()
    router.add("GET", "/users/{user_id}/posts/{post_id}", "show_post")

    assert router.match("GET", "/users/42/posts/7") == Match(
        "show_post",
        {"user_id": "42", "post_id": "7"},
    )


def test_ignores_query_string_for_static_route():
    router = Router()
    router.add("GET", "/search", "search")

    assert router.match("GET", "/search?q=python") == Match("search", {})
