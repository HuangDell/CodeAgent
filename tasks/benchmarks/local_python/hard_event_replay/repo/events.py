from dataclasses import dataclass


@dataclass(frozen=True)
class ReplayResult:
    balances: dict[str, int]
    rejected_ids: list[str]
