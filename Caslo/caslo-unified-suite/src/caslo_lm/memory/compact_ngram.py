from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Iterable

from caslo_lm.memory.retrieve import Candidate
from caslo_live.zeckendorf import encode


@dataclass(frozen=True)
class CompactRetrieval:
    depth: int
    candidates: tuple[Candidate, ...]
    contexts_touched: int

    def to_dict(self) -> dict:
        return {
            "depth": self.depth,
            "candidates": [{"token_id": c.token_id, "support": c.support} for c in self.candidates],
            "contexts_touched": self.contexts_touched,
        }


class CompactNGramMemory:
    """Small conventional control memory used only to provide competing local candidates."""

    def __init__(self, max_context: int = 4):
        self.max_context = int(max_context)
        self.root: Counter[int] = Counter()
        self.tables: list[dict[tuple[int, ...], Counter[int]]] = [defaultdict(Counter) for _ in range(self.max_context + 1)]
        self.tokens = 0

    def observe(self, tokens: Iterable[int]) -> None:
        seq = [int(x) for x in tokens]
        self.tokens += len(seq)
        for i, tok in enumerate(seq):
            self.root[tok] += 1
            for d in range(1, min(self.max_context, i) + 1):
                self.tables[d][tuple(seq[i-d:i])][tok] += 1

    def retrieve(self, history: Iterable[int], *, top_k: int = 3) -> CompactRetrieval:
        h = [int(x) for x in history]
        touched = 0
        for d in range(min(self.max_context, len(h)), 0, -1):
            touched += 1
            row = self.tables[d].get(tuple(h[-d:]))
            if row:
                top = row.most_common(int(top_k))
                return CompactRetrieval(d, tuple(Candidate(tok, cnt, encode(cnt)) for tok, cnt in top), touched)
        top = self.root.most_common(int(top_k))
        return CompactRetrieval(0, tuple(Candidate(tok, cnt, encode(cnt)) for tok, cnt in top), touched + 1)
