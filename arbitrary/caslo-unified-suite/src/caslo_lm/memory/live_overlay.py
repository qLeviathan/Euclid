from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Iterable, Sequence


@dataclass(frozen=True)
class LiveCandidates:
    order: int
    candidates: tuple[tuple[int, int], ...]
    orders_touched: int

    def to_dict(self):
        return {"order": self.order, "candidates": [{"token_id": t, "support": c} for t,c in self.candidates], "orders_touched": self.orders_touched}


class FrozenLiveOverlay:
    """Prompt-local transition graph used as the frozen M-2 arbitration control."""

    def __init__(self, tokens: Iterable[int], *, max_order: int = 8):
        self.max_order = int(max_order)
        self.prompt = tuple(int(x) for x in tokens)
        self.tables = [defaultdict(Counter) for _ in range(self.max_order + 1)]
        self.root = Counter(self.prompt)
        for i, tok in enumerate(self.prompt):
            for d in range(1, min(self.max_order, i) + 1):
                self.tables[d][self.prompt[i-d:i]][tok] += 1
        self.prompt_windows: dict[int, set[tuple[int,...]]] = {}
        for d in range(1, self.max_order + 1):
            self.prompt_windows[d] = {self.prompt[i:i+d] for i in range(0, max(0, len(self.prompt)-d+1))}

    def candidates(self, history: Sequence[int], *, top_k: int | None = None, allow_root: bool = False) -> LiveCandidates:
        h = tuple(int(x) for x in history)
        touched = 0
        for d in range(min(self.max_order, len(h)), 0, -1):
            touched += 1
            row = self.tables[d].get(h[-d:])
            if row:
                vals = row.most_common(top_k) if top_k is not None else sorted(row.items(), key=lambda x: (-x[1], x[0]))
                return LiveCandidates(d, tuple((int(t),int(c)) for t,c in vals), touched)
        if allow_root:
            vals = self.root.most_common(top_k)
            return LiveCandidates(0, tuple((int(t),int(c)) for t,c in vals), touched+1)
        return LiveCandidates(0, tuple(), touched)

    def window_seen_in_prompt(self, window: Sequence[int]) -> bool:
        w = tuple(int(x) for x in window)
        return w in self.prompt_windows.get(len(w), set())
