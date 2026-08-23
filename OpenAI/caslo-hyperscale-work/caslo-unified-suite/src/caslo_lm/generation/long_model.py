from __future__ import annotations

from collections import deque
from dataclasses import dataclass

from caslo_live.canonicalizer import Canonicalizer, state_hash32
from caslo_live.zeckendorf import encode, bitstring, fib_table
from caslo_lm.memory.retrieve import Candidate, retrieve
from caslo_lm.memory.hierarchical import HierarchicalContext
from .interact import interact_candidate
from .resolve import resolve


@dataclass(frozen=True)
class AssociativeProtocol:
    fact_marker: int = 512
    query_marker: int = 513
    key_width: int = 2

    @property
    def fact_span(self) -> int:
        return self.key_width + 2

    @property
    def query_span(self) -> int:
        return self.key_width + 1


class HierarchicalCASLOModel:
    """CASLO model with bounded live suffix + hierarchical long-context state.

    Bulk prompt construction uses exact additive confluence to construct the same
    canonical physical landing without materializing millions of evidence events.
    Generated steps still use the evidence-grade canonicalizer and full interaction
    traces.  The long history itself is represented by HierarchicalContext summaries
    plus an external append-only corpus/trace, not by a Python list of all tokens.
    """

    def __init__(self, memory, *, width: int = 2048, temporal_base: int = 32,
                 block_size: int = 256, fanout: int = 16,
                 protocol: AssociativeProtocol | None = None):
        self.memory = memory
        self.width = int(width)
        self.temporal_base = int(temporal_base)
        self.protocol = protocol or AssociativeProtocol()
        tail_len = max(getattr(memory, "max_context", 8), self.protocol.fact_span, self.protocol.query_span) + 2
        self.tail = deque(maxlen=tail_len)
        self.protocol_window = deque(maxlen=self.protocol.fact_span)
        self.hierarchy = HierarchicalContext(block_size=block_size, fanout=fanout, local_tail=tail_len)
        self.fabric = Canonicalizer(self.width)
        self.total_physical_value = 0
        self.step = 0
        self.trace: list[dict] = []
        self._fib = fib_table(self.width)
        self._weight_cache: dict[int, int] = {}

    def _positions(self, token_id: int) -> list[int]:
        return [self.temporal_base + i for i, b in enumerate(encode(int(token_id) + 1)) if b]

    def _weight(self, token_id: int) -> int:
        t = int(token_id)
        w = self._weight_cache.get(t)
        if w is None:
            w = sum(self._fib[p] for p in self._positions(t))
            self._weight_cache[t] = w
        return w

    def _observe_semantic(self, token_id: int) -> None:
        t = int(token_id)
        self.hierarchy.observe_token(t)
        self.tail.append(t)
        self.protocol_window.append(t)
        self.step += 1
        if len(self.protocol_window) == self.protocol.fact_span:
            row = tuple(self.protocol_window)
            if row[0] == self.protocol.fact_marker:
                key = row[1:1 + self.protocol.key_width]
                value = row[-1]
                self.hierarchy.add_fact(key, value, position=self.step - self.protocol.fact_span)

    def prime_stream(self, tokens) -> "HierarchicalCASLOModel":
        for token in tokens:
            t = int(token)
            self._observe_semantic(t)
            self.total_physical_value += self._weight(t)
        state = encode(self.total_physical_value)
        if len(state) >= self.width - 4:
            raise ValueError("bulk prompt physical landing exceeds configured fabric width")
        self.fabric.load(state)
        return self

    def _hierarchical_candidates(self):
        qspan = self.protocol.query_span
        if len(self.tail) < qspan:
            return None
        row = tuple(list(self.tail)[-qspan:])
        if row[0] != self.protocol.query_marker:
            return None
        key = row[1:]
        lookup = self.hierarchy.lookup(key)
        if not lookup.found:
            return {"lookup": lookup, "candidates": ()}
        c = Candidate(int(lookup.value), 1, encode(1))
        return {"lookup": lookup, "candidates": (c,)}

    def _commit(self, token_id: int, schedule: str):
        pos = self._positions(token_id)
        groups = [pos] if schedule == "simultaneous" else [[p] for p in sorted(pos, reverse=(schedule == "high_to_low"))]
        events = []; rules = cycles = 0; touched = set()
        before = self.fabric.snapshot()
        for g in groups:
            if not g:
                continue
            r = self.fabric.inject_positions(g) if len(g) > 1 else self.fabric.inject(g[0], 1)
            events.extend(e.to_dict() for e in r.events)
            rules += r.rules; cycles += r.cycles; touched.update(r.touched)
        self.total_physical_value += self._weight(token_id)
        self._observe_semantic(token_id)
        return {
            "token_id": int(token_id), "schedule": schedule,
            "before": bitstring(before), "after": bitstring(self.fabric.snapshot()),
            "state_hash32": state_hash32(self.fabric.snapshot()),
            "metrics": {"rules": rules, "cycles": cycles, "touched": len(touched)},
            "events": events,
        }

    def generate_step(self):
        hr = self._hierarchical_candidates()
        source = "hierarchy" if hr is not None and hr["candidates"] else "local_memory"
        if source == "hierarchy":
            candidates = hr["candidates"]
            depth = self.protocol.key_width
            retrieval_record = {"source": "hierarchy", **hr["lookup"].to_dict()}
        else:
            r = retrieve(list(self.tail), self.memory)
            candidates = r.candidates
            depth = r.depth
            retrieval_record = {"source": "local_memory", **r.to_dict()}
        if not candidates:
            raise RuntimeError("no continuation candidate")
        current = self.fabric.snapshot()
        interactions = [interact_candidate(current, c.token_id, c.support, depth, self.width, self.temporal_base) for c in candidates]
        winner = resolve(interactions)
        commit = self._commit(winner.token_id, winner.best_schedule)
        rec = {
            "step": self.step,
            "retrieval": retrieval_record,
            "candidates": [x.to_dict() for x in interactions],
            "winner": winner.to_dict(),
            "commit": commit,
        }
        self.trace.append(rec)
        return winner.token_id, rec
