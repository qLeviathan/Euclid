from __future__ import annotations

from dataclasses import dataclass, asdict
from enum import IntEnum
from typing import Any


class Rule(IntEnum):
    INJECT = 1
    SPLIT = 2
    CARRY = 3
    COMMIT = 4
    ERROR = 255


@dataclass(frozen=True)
class TraceEvent:
    seq: int
    event_id: int
    cycle: int
    rule: Rule
    position: int = 0
    before: int = 0
    after: int = 0
    aux_a: int = 0
    aux_b: int = 0
    frontier_size: int = 0
    state_hash32: int = 0

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["rule"] = self.rule.name
        return d
