from __future__ import annotations

from dataclasses import dataclass
from collections import defaultdict

from caslo_live.zeckendorf import trim, is_canonical


@dataclass(frozen=True)
class SparseMetrics:
    state: tuple[int, ...]
    cycles: int
    rules: int
    touched: int
    max_frontier: int
    changed_bits: int


def _rule_positions(kind: str, i: int) -> tuple[int, ...]:
    if kind == "split":
        if i == 0:
            return (0, 1)
        if i == 1:
            return (0, 1, 2)
        return (i - 2, i, i + 1)
    return (i, i + 1, i + 2)


def _neighborhood(positions, radius: int = 3, width: int = 2048) -> set[int]:
    out: set[int] = set()
    for p in positions:
        lo = max(0, int(p) - radius)
        hi = min(width, int(p) + radius + 1)
        out.update(range(lo, hi))
    return out


class SparseMetricsCanonicalizer:
    """Trace-free differential twin of the CASLO frontier canonicalizer.

    This class exists for hyperscale measurements.  It executes the same split/carry
    selection law but does not allocate TraceEvent objects and does not compute CRCs.
    Evidence-grade runs should still use caslo_live.canonicalizer.Canonicalizer.
    """

    def __init__(self, width: int = 2048):
        self.width = int(width)
        self.state = [0] * self.width

    def load(self, state) -> None:
        d = [int(x) for x in state]
        if len(d) > self.width:
            raise ValueError("state exceeds configured width")
        if not is_canonical(trim(d)):
            raise ValueError("load requires canonical state")
        self.state = d + [0] * (self.width - len(d))

    def snapshot(self) -> tuple[int, ...]:
        return trim(self.state)

    def inject(self, position: int, magnitude: int = 1) -> SparseMetrics:
        if magnitude < 0:
            raise ValueError("magnitude must be nonnegative")
        if not 0 <= int(position) < self.width - 4:
            raise ValueError("position outside safe fabric range")
        before = self.snapshot()
        self.state[int(position)] += int(magnitude)
        return self._settle({int(position)}, before)

    def inject_positions(self, positions) -> SparseMetrics:
        pos = [int(p) for p in positions]
        if not pos:
            raise ValueError("empty perturbation")
        if any(p < 0 or p >= self.width - 4 for p in pos):
            raise ValueError("position outside safe fabric range")
        before = self.snapshot()
        for p in pos:
            self.state[p] += 1
        return self._settle(set(pos), before)

    def _settle(self, initial: set[int], before_state: tuple[int, ...]) -> SparseMetrics:
        active = _neighborhood(initial, width=self.width)
        touched = set(initial)
        cycles = 0
        rules = 0
        max_frontier = 0

        while True:
            candidates: list[tuple[str, int]] = []
            for i in sorted(active):
                if i < self.width - 3 and self.state[i] >= 2:
                    candidates.append(("split", i))
            for i in sorted(active):
                if i < self.width - 3 and self.state[i] >= 1 and self.state[i + 1] >= 1:
                    candidates.append(("carry", i))
            if not candidates:
                break

            selected: list[tuple[str, int]] = []
            used: set[int] = set()
            for kind, i in candidates:
                ps = set(_rule_positions(kind, i))
                if ps.isdisjoint(used):
                    selected.append((kind, i))
                    used |= ps
            if not selected:
                raise RuntimeError("frontier has violations but no selectable rewrite")

            cycles += 1
            max_frontier = max(max_frontier, len(selected))
            delta: defaultdict[int, int] = defaultdict(int)
            for kind, i in selected:
                if kind == "split":
                    delta[i] -= 2
                    if i == 0:
                        delta[1] += 1
                    elif i == 1:
                        delta[0] += 1
                        delta[2] += 1
                    else:
                        delta[i - 2] += 1
                        delta[i + 1] += 1
                else:
                    delta[i] -= 1
                    delta[i + 1] -= 1
                    delta[i + 2] += 1

            changed: set[int] = set()
            for p, dv in delta.items():
                if not dv:
                    continue
                nxt = self.state[p] + dv
                if nxt < 0:
                    raise AssertionError("negative transient digit")
                if nxt != self.state[p]:
                    self.state[p] = nxt
                    changed.add(p)
            rules += len(selected)
            touched.update(changed)
            # A canonical state can only acquire new violations adjacent to digits
            # changed in the preceding cycle, so the active shell can contract.
            active = _neighborhood(changed, width=self.width)
            if cycles > self.width * 4:
                raise RuntimeError("canonicalizer failed to converge")

        out = self.snapshot()
        if not is_canonical(out):
            raise AssertionError("settle ended noncanonical")
        n = max(len(before_state), len(out))
        changed_bits = sum(
            (before_state[i] if i < len(before_state) else 0) != (out[i] if i < len(out) else 0)
            for i in range(n)
        )
        return SparseMetrics(out, cycles, rules, len(touched), max_frontier, changed_bits)
