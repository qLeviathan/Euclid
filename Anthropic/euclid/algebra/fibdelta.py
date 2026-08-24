"""euclid.algebra.fibdelta — the delta-from-max-F code, left to right (Book VIII-D).

DEFINITION. For a value v >= 1 write the greedy Zeckendorf walk FROM THE TOP:

    k0 = sigma(v)                 the largest shell with F(k0) <= v
    r1 = v - F(k0)                the delta from max F
    k1 = sigma(r1), r2 = r1 - F(k1), ...   until the remainder is zero.

The code of v is (k0; d1, d2, ...) where d_i = k_{i-1} - k_i. Greediness
forces every d_i >= 2, so the code is the top shell followed by the gap
sequence, read left to right, coarse to fine.

PROPOSITION 1 (bijection). The map v -> (k0; d1..dm) is a bijection between
positive integers and sequences with k0 >= 2, d_i >= 2, and sum of gaps
< k0 - 1. It is the same partition of v the tape already writes — only the
READING ORDER changes, magnitude first.

PROPOSITION 2 (prefixes are pools). Fix p >= 0. Two values share the first
p symbols of their code exactly when they lie in the same residue box:
the same top shells k0 > k1 > ... > k_{p-1} and remainders both in
[0, F(k_{p-1})). So a PREFIX names a set of values — a pool — and the pools
at depth p partition the whole space. Deeper prefix, finer pool; the empty
prefix is one pool holding everything; the full code is a pool of size one.

WHY THIS IS THE COVERAGE ARM. The estate's address is injective, and an
injective key gives an unlearned context nothing to resolve to (the
quotient-pooled fall-through question, LUT_ALLOCATION_DECISION 2026-07-24).
Pooling by prefix is the canonical many-to-one coarsening: back off by
DROPPING FINE DETAIL of each token instead of dropping whole tokens off the
end of the window. The window keeps its length; the symbols lose precision
— magnitude class first, exact identity last.

Everything integer. NO FLOAT, NO HASH: the pool id is the prefix itself.
"""
from .fibonacci import F
from .shells import shell_index
from .zeckendorf import SHELL_LO


def encode(v: int):
    """v -> (k0, gaps tuple). The left-to-right delta-from-max-F walk."""
    if v < 1:
        raise ValueError("fibdelta is defined for v >= 1")
    k0 = shell_index(v)
    gaps = []
    r = v - F(k0)
    k = k0
    while r:
        nk = shell_index(r)
        gaps.append(k - nk)
        r -= F(nk)
        k = nk
    return k0, tuple(gaps)


def decode(k0: int, gaps) -> int:
    v = F(k0)
    k = k0
    for d in gaps:
        k -= d
        if k < SHELL_LO:
            raise ValueError("gap walks below the shell floor")
        v += F(k)
    return v


def pool(v: int, depth: int):
    """The depth-p prefix of v's code: (k0,) at depth 1, (k0, d1) at 2, ...
    Depth 0 is the universal pool. Depths past the code's length return the
    full code — the pool of size one."""
    k0, gaps = encode(v)
    if depth <= 0:
        return ()
    return (k0,) + tuple(gaps[:depth - 1])


def pool_id(v: int, depth: int) -> int:
    """The pool as ONE integer, usable anywhere a token id is usable, so the
    existing fold/memory machinery indexes pools without modification.

    Injective over pools by construction: the prefix symbols are packed in a
    mixed radix where every place exceeds its symbol's range (k0 < 64, each
    gap < 64 since shells live in [2, 46] here). An assert guards the range
    rather than clamping it."""
    p = pool(v, depth)
    out = 1                                   # depth marker: () -> 1
    for s in p:
        assert 0 <= s < 64, "symbol outside the packing radix"
        out = (out << 6) | s
    return out


def pool_sizes(values, depth: int):
    """How many values share each pool at this depth — the coarsening ratio."""
    boxes = {}
    for v in values:
        boxes.setdefault(pool(v, depth), 0)
        boxes[pool(v, depth)] += 1
    return boxes
