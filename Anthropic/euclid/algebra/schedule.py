"""euclid.algebra.schedule — Book XVII: realization paths as objects.

The semantic result (the canonical fixpoint) and the path taken to it are
separate. legal_schedules enumerates distinct firing orders for small states;
sweep() is the one-clock-parallel schedule (all R3, then all disjoint R1 —
the schedule under which the seven-carry bound holds, per this session's BFS).
Work is counted in firings and in changed bits, so schedules can be compared
at fixed semantics.
"""
from .zeckendorf import canonicalize, SHELL_LO

def redexes(M):
    out = []
    for k in sorted(M):
        if M.get(k, 0) >= 2:
            out.append(("R3", k))
    for k in sorted(M):
        if M.get(k, 0) >= 1 and M.get(k + 1, 0) >= 1:
            out.append(("R1", k))
    return out

def fire(M, rule, k):
    M = dict(M)
    if rule == "R3":
        M[k] -= 2; M[k + 1] = M.get(k + 1, 0) + 1
        d = k - 2
        if d >= SHELL_LO: M[d] = M.get(d, 0) + 1
        elif d == 1:      M[SHELL_LO] = M.get(SHELL_LO, 0) + 1
        bits = 3
    else:
        M[k] -= 1; M[k + 1] -= 1; M[k + 2] = M.get(k + 2, 0) + 1
        bits = 3
    return {x: v for x, v in M.items() if v}, bits

def all_paths(M, cap=2000):
    """Every maximal firing sequence from M (small states only). Returns list of
    (final_frozen_state, n_firings, bits_changed)."""
    out = []
    stack = [(M, 0, 0)]
    while stack and len(out) < cap:
        S, n, b = stack.pop()
        rs = redexes(S)
        if not rs:
            out.append((tuple(sorted(S.items())), n, b)); continue
        for rule, k in rs:
            T, bits = fire(S, rule, k)
            stack.append((T, n + 1, b + bits))
    return out

def sweep(M):
    """One clock: all R3 collisions, then all disjoint R1 pairs. Returns
    (state, fired?, bits)."""
    M = dict(M); fired = False; bits = 0
    for k in sorted(M):
        v = M.get(k, 0)
        if v >= 2:
            p = v >> 1
            M[k] = v - (p << 1); M[k + 1] = M.get(k + 1, 0) + p
            d = k - 2
            if d >= SHELL_LO: M[d] = M.get(d, 0) + p
            elif d == 1:      M[SHELL_LO] = M.get(SHELL_LO, 0) + p
            fired = True; bits += 3 * p
    used = set()
    for k in sorted(M):
        if k in used or k + 1 in used: continue
        if M.get(k, 0) >= 1 and M.get(k + 1, 0) >= 1:
            M[k] -= 1; M[k + 1] -= 1; M[k + 2] = M.get(k + 2, 0) + 1
            used |= {k, k + 1}; fired = True; bits += 3
    return {x: v for x, v in M.items() if v}, fired, bits

def clocks_to_canonical(M, cap=64):
    M = dict(M); n = 0; work = 0
    while n < cap:
        M, fired, bits = sweep(M)
        if not fired: break
        n += 1; work += bits
    return M, n, work
