from dataclasses import dataclass


@dataclass(frozen=True)
class Match:
    handler: str
    params: dict[str, str]


class Router:
    def __init__(self):
        self._routes = []

    def add(self, method, pattern, handler):
        self._routes.append((method.upper(), pattern, handler))

    def match(self, method, path):
        method = method.upper()
        for route_method, pattern, handler in self._routes:
            if route_method != method:
                continue
            if pattern == path:
                return Match(handler=handler, params={})
            params = _match_params(pattern, path)
            if params is not None:
                return Match(handler=handler, params=params)
        return None


def _match_params(pattern, path):
    pattern_parts = pattern.strip("/").split("/")
    path_parts = path.strip("/").split("/")
    if len(pattern_parts) != len(path_parts):
        return None
    params = {}
    for expected, actual in zip(pattern_parts, path_parts):
        if expected.startswith("{") and expected.endswith("}"):
            params[expected[1:-1]] = actual
        elif expected != actual:
            return None
    return params
