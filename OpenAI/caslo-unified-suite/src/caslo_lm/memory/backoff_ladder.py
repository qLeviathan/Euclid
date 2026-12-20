"""backoff_ladder — the (n, m) delta-gram retrieval ladder.

DEFINITIONS (every term stated before use).
  symbol          one unit of the stream: a byte in the byte runtime, a
                  token id in the token runtime. Alphabet size is V.
  sigma(v)        the shell address of a value v >= 1: the unique k with
                  F(k) <= v < F(k+1), F the Fibonacci sequence with
                  F(2) = 1, F(3) = 2. sigma is the top shell of the value's
                  Zeckendorf word, so it is computed by the same greedy walk
                  the canonicalizer performs — no new mechanism.
  pool of s       sigma(s + 1): a many-to-one coarsening of the symbol into
                  its magnitude class. For V = 256 the pool alphabet has 12
                  members; for V = 50,257 it has 23.
  exact key E(n)  the tuple of the n most recent symbols.
  mixed key M(e, n), e < n
                  the n-slot key whose e newest slots are exact symbols and
                  whose n - e older slots are pools — the delta-from-max-F
                  precision profile at the window level: newest exact,
                  older coarse.
  ladder          keys tried finest-first. ORDERING LAW: M(e, n) matches a
                  subset of what E(e) matches (it adds pooled constraints
                  on older slots), so every M(e, n) must be tried BEFORE
                  E(e); after E(e) fails, M(e, n) is empty by inclusion.
                  This law was learned by counterexample on the 2026-08-24
                  silicon capture: a ladder that placed M(3, n) after E(3)
                  measured byte-identical to plain backoff because the
                  mixed arms were unreachable.
  resolution      within the serving key: highest count, then smallest
                  symbol. Unchanged from the system's frozen law.
  m-span          with memory frozen, the number of consecutive future
                  symbols the ladder reproduces from a position — the
                  forward reach of one lookup (measured on the capture:
                  median 9, p90 163, max 384 at byte level).

MEASURED CONTEXT FOR CHOOSING THIS LADDER (silicon capture, online-causal
regime, 54,272 steps): deployed 8-or-0 law 54.75%; full exact backoff
69.77%; the mixed arms at byte level add no net accuracy (69.60%) because a
256-ary alphabet on a 54 KB corpus rarely exhausts exact support — but at
the 50,257-ary token alphabet the pooled coarse end rescued 100% of
fall-to-unigram contexts with the right answer present 29.4% of the time.
The ladder therefore ships with mixed arms ON for token runtimes and OFF by
default for byte runtimes, and every serve reports which arm answered.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Iterable, Sequence

_FIB = [0, 1]
while _FIB[-1] <= 1 << 40:
    _FIB.append(_FIB[-1] + _FIB[-2])


def sigma(v: int) -> int:
    """The shell address of v >= 1 (integer bisection; no logarithms)."""
    if v < 1:
        raise ValueError("sigma is defined for v >= 1")
    lo, hi = 2, len(_FIB) - 2
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if _FIB[mid] <= v:
            lo = mid
        else:
            hi = mid - 1
    return lo


@dataclass(frozen=True)
class LadderServe:
    arm: str                 # "E8", "M(3,8)", "0"
    candidates: tuple        # ((symbol, count), ...) resolver-ordered
    keys_tried: int

    def to_dict(self) -> dict:
        return {"arm": self.arm, "keys_tried": self.keys_tried,
                "candidates": [list(c) for c in self.candidates[:8]]}


class BackoffLadderMemory:
    """Online-causal ladder memory: observe after predict, never before."""

    def __init__(self, max_order: int = 8, exact_floor: int = 3,
                 mixed: bool | None = None, vocab: int | None = None):
        self.N = int(max_order)
        self.exact_floor = int(exact_floor)
        # mixed arms default ON for token-scale alphabets, OFF for bytes,
        # per the measured context above; the caller may force either.
        self.mixed = bool(mixed) if mixed is not None else (
            vocab is None or vocab > 4096)
        self.tables: dict = defaultdict(Counter)
        self.root: Counter = Counter()
        self.pool_cache: dict[int, int] = {}

    def _pool(self, s: int) -> int:
        p = self.pool_cache.get(s)
        if p is None:
            p = sigma(s + 1)
            self.pool_cache[s] = p
        return p

    def _keys(self, hist: Sequence[int]):
        h = list(hist)
        n = len(h)
        for k in range(min(self.N, n), self.exact_floor, -1):
            yield ("E", k, tuple(h[n - k:]))
        for e in range(min(self.exact_floor, n), 0, -1):
            if self.mixed:
                for span in (self.N, (self.N + e) // 2 + 1):
                    if span > e and n >= span:
                        pools = tuple(self._pool(x) for x in h[n - span:n - e])
                        yield ("M", e, span, pools, tuple(h[n - e:]))
            yield ("E", e, tuple(h[n - e:]))

    def serve(self, hist: Sequence[int]) -> LadderServe:
        tried = 0
        for key in self._keys(hist):
            tried += 1
            d = self.tables.get(key)
            if d:
                ranked = tuple(sorted(d.items(), key=lambda kv: (-kv[1], kv[0])))
                arm = (f"E{key[1]}" if key[0] == "E"
                       else f"M({key[1]},{key[2]})")
                return LadderServe(arm, ranked, tried)
        ranked = tuple(sorted(self.root.items(), key=lambda kv: (-kv[1], kv[0])))
        return LadderServe("0", ranked, tried)

    def observe_step(self, hist: Sequence[int], nxt: int) -> None:
        for key in self._keys(hist):
            self.tables[key][nxt] += 1
        self.root[nxt] += 1

    def observe(self, seq: Iterable[int]) -> "BackoffLadderMemory":
        s = [int(x) for x in seq]
        for i in range(len(s)):
            self.observe_step(s[:i], s[i])
        return self
