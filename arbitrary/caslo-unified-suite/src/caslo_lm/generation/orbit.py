from __future__ import annotations

from dataclasses import dataclass, field
from typing import Sequence


@dataclass
class OrbitMeter:
    """Exact deterministic context-state orbit meter."""
    order: int = 8
    first_seen: dict[tuple[int,...], int] = field(default_factory=dict)
    first_repeat_step: int | None = None
    period: int | None = None
    repeat_count: int = 0

    def observe(self, history: Sequence[int], step: int) -> dict:
        key = tuple(int(x) for x in history[-self.order:]) if self.order > 0 else tuple()
        prior = self.first_seen.get(key)
        repeated = prior is not None
        p = None
        if repeated:
            self.repeat_count += 1
            p = int(step) - int(prior)
            if self.first_repeat_step is None:
                self.first_repeat_step = int(step)
                self.period = p
        else:
            self.first_seen[key] = int(step)
        return {"state_key": list(key), "repeated": repeated, "previous_step": prior, "period_if_repeat": p}

    def summary(self) -> dict:
        return {"states_seen": len(self.first_seen), "first_repeat_step": self.first_repeat_step, "period": self.period, "repeat_count": self.repeat_count}
