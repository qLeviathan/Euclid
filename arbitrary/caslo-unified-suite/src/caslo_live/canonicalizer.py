from __future__ import annotations

import zlib
from dataclasses import dataclass
from collections import defaultdict

from .events import Rule, TraceEvent
from .zeckendorf import trim, is_canonical


def rule_positions(rule: Rule, i: int) -> tuple[int, ...]:
    if rule == Rule.SPLIT:
        if i == 0:
            return (0, 1)
        if i == 1:
            return (0, 1, 2)
        return (i - 2, i, i + 1)
    if rule == Rule.CARRY:
        return (i, i + 1, i + 2)
    return (i,)


def local_neighborhood(positions, radius: int = 4) -> set[int]:
    out: set[int] = set()
    for p in positions:
        out.update(range(max(0, int(p) - radius), int(p) + radius + 1))
    return out


def state_hash32(state) -> int:
    # Audit checksum only, not model state and not cryptographic provenance.
    b = bytes(int(x) & 0xFF for x in trim(state))
    return zlib.crc32(b) & 0xFFFFFFFF


@dataclass
class SettleResult:
    state: tuple[int, ...]
    events: list[TraceEvent]
    cycles: int
    rules: int
    touched: tuple[int, ...]


class Canonicalizer:
    """Reference model for local Fibonacci split/carry relaxation.

    SPLIT:
      2F_2 -> F_3
      2F_3 -> F_2 + F_4
      2F_i -> F_{i-2} + F_{i+1}, i>=2 in zero-based storage
    CARRY:
      F_i + F_{i+1} -> F_{i+2}
    """

    def __init__(self, width: int = 2048):
        self.width = width
        self.state = [0] * width
        self.seq = 0
        self.event_id = 0

    def load(self, state) -> None:
        d = list(int(x) for x in state)
        if len(d) > self.width:
            raise ValueError("state exceeds configured width")
        self.state = d + [0] * (self.width - len(d))
        if not is_canonical(trim(self.state)):
            raise ValueError("load requires canonical state")

    def snapshot(self) -> tuple[int, ...]:
        return trim(self.state)

    def _emit(self, **kwargs) -> TraceEvent:
        ev = TraceEvent(seq=self.seq, event_id=self.event_id, **kwargs)
        self.seq += 1
        return ev

    def inject(self, position: int, magnitude: int = 1) -> SettleResult:
        if magnitude < 0:
            raise ValueError("magnitude must be nonnegative")
        if not 0 <= position < self.width - 4:
            raise ValueError("position outside safe fabric range")
        self.event_id += 1
        events: list[TraceEvent] = []
        before = self.state[position]
        self.state[position] += magnitude
        events.append(self._emit(cycle=0, rule=Rule.INJECT, position=position,
                                 before=before, after=self.state[position], aux_a=magnitude,
                                 frontier_size=1, state_hash32=state_hash32(self.state)))
        settle = self._settle_parallel({position})
        events.extend(settle.events)
        events.append(self._emit(cycle=settle.cycles, rule=Rule.COMMIT,
                                 position=position, before=0, after=0,
                                 aux_a=settle.rules, aux_b=len(settle.touched),
                                 frontier_size=0, state_hash32=state_hash32(self.state)))
        return SettleResult(trim(self.state), events, settle.cycles, settle.rules, settle.touched)

    def inject_positions(self, positions: list[int]) -> SettleResult:
        """Inject a sparse token address simultaneously, one unit per active position."""
        if not positions:
            raise ValueError("empty perturbation")
        if any(p < 0 or p >= self.width - 4 for p in positions):
            raise ValueError("position outside safe fabric range")
        self.event_id += 1
        events: list[TraceEvent] = []
        for p in positions:
            before = self.state[p]
            self.state[p] += 1
            events.append(self._emit(cycle=0, rule=Rule.INJECT, position=p,
                                     before=before, after=self.state[p], aux_a=1,
                                     frontier_size=len(positions), state_hash32=state_hash32(self.state)))
        settle = self._settle_parallel(set(positions))
        events.extend(settle.events)
        events.append(self._emit(cycle=settle.cycles, rule=Rule.COMMIT, position=min(positions),
                                 aux_a=settle.rules, aux_b=len(settle.touched),
                                 state_hash32=state_hash32(self.state)))
        return SettleResult(trim(self.state), events, settle.cycles, settle.rules, settle.touched)

    def _settle_parallel(self, init_positions: set[int]) -> SettleResult:
        active = local_neighborhood(init_positions)
        events: list[TraceEvent] = []
        touched: set[int] = set(init_positions)
        cycles = rules = 0
        while True:
            candidates: list[tuple[Rule, int]] = []
            for i in sorted(active):
                if i < self.width - 3 and self.state[i] >= 2:
                    candidates.append((Rule.SPLIT, i))
            for i in sorted(active):
                if i < self.width - 3 and self.state[i] >= 1 and self.state[i + 1] >= 1:
                    candidates.append((Rule.CARRY, i))
            if not candidates:
                break
            selected: list[tuple[Rule, int]] = []
            used: set[int] = set()
            for rule, i in candidates:
                ps = set(rule_positions(rule, i))
                if ps.isdisjoint(used):
                    selected.append((rule, i))
                    used |= ps
            cycles += 1
            delta: defaultdict[int, int] = defaultdict(int)
            metadata: list[tuple[Rule, int, tuple[int, ...]]] = []
            for rule, i in selected:
                ps = rule_positions(rule, i)
                metadata.append((rule, i, ps))
                if rule == Rule.SPLIT:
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
            before_map = {p: self.state[p] for p in delta}
            for p, dv in delta.items():
                if dv:
                    nxt = self.state[p] + dv
                    if nxt < 0:
                        raise AssertionError("negative transient digit")
                    self.state[p] = nxt
                    changed.add(p)
            rules += len(selected)
            touched |= changed
            for rule, i, ps in metadata:
                # before/after refer to the rule's focal digit. aux fields describe children.
                children = [p for p in ps if p != i]
                events.append(self._emit(cycle=cycles, rule=rule, position=i,
                                         before=before_map.get(i, 0), after=self.state[i],
                                         aux_a=children[0] if children else 0,
                                         aux_b=children[1] if len(children) > 1 else 0,
                                         frontier_size=len(selected),
                                         state_hash32=state_hash32(self.state)))
            active |= local_neighborhood(changed)
            if cycles > self.width * 4:
                raise RuntimeError("canonicalizer failed to converge")
        if not is_canonical(trim(self.state)):
            raise AssertionError("settle ended noncanonical")
        return SettleResult(trim(self.state), events, cycles, rules, tuple(sorted(touched)))
