from dataclasses import dataclass


@dataclass(frozen=True)
class Dispatch:
    endpoint: str
    params: dict[str, str]


class Dispatcher:
    def __init__(self):
        self._rules = []

    def add(self, method, pattern, endpoint):
        self._rules.append((method.upper(), pattern, endpoint))

    def dispatch(self, method, path):
        method = method.upper()
        for rule_method, pattern, endpoint in self._rules:
            if rule_method != method:
                continue
            params = _match(pattern, path)
            if params is not None:
                return Dispatch(endpoint, params)
        return None


def _match(pattern, path):
    pattern_parts = pattern.strip("/").split("/")
    path_parts = path.strip("/").split("/")
    if len(pattern_parts) != len(path_parts):
        return None

    params = {}
    for expected, actual in zip(pattern_parts, path_parts):
        if expected.startswith("<") and expected.endswith(">"):
            params[expected[1:-1]] = actual
        elif expected != actual:
            return None
    return params
