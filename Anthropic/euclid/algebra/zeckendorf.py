"""euclid.algebra.zeckendorf — canonical states, the cascade, and its trace.

Definition 2 (Book II): canonical iff z_k in {0,1} and z_k*z_{k+1}=0, shells k>=2.
A state is a dict {shell: multiplicity} during composition; canonical states are
also carried as int bitmasks (bit i = shell i+SHELL_LO).

The mathematical oracle is encode_value (greedy, unique by Zeckendorf's theorem).
The computational mechanism is canonicalize (local R1/R3 rewriting). Proposition
1-3 (value preservation, idempotence, uniqueness) require them to agree; the
tests enforce it.

canonicalize records its realization path (Book II): every firing with rule,
site, changed bits; propagation distance; transient occupancy.
"""
from .fibonacci import F

SHELL_LO = 2

def value(Z: dict) -> int:
    """V(Z) = sum z_k F_k over the multiset."""
    return sum(F(k) * m for k, m in Z.items())

def encode_value(n: int) -> list:
    """Greedy Zeckendorf: ascending shell list. The ORACLE."""
    if n < 0:
        raise ValueError("negative value")
    out = []
    k = SHELL_LO
    while F(k + 1) <= n:
        k += 1
    while n > 0 and k >= SHELL_LO:
        if F(k) <= n:
            out.append(k); n -= F(k); k -= 2
        else:
            k -= 1
    out.reverse()
    return out

def validate(Z: dict) -> bool:
    """Canonical: 0/1 multiplicity, no adjacent shells, shells >= SHELL_LO."""
    ks = sorted(k for k, m in Z.items() if m)
    return (all(Z[k] == 1 for k in ks)
            and all(k >= SHELL_LO for k in ks)
            and all(b - a >= 2 for a, b in zip(ks, ks[1:])))

def mask_of(shells) -> int:
    m = 0
    for k in shells:
        m |= 1 << (k - SHELL_LO)
    return m

def shells_of(mask: int) -> list:
    out = []; k = SHELL_LO
    while mask:
        if mask & 1:
            out.append(k)
        mask >>= 1; k += 1
    return out

def canonicalize(Z: dict, trace: bool = False):
    """Local rewriting to fixpoint. Fires the LOWEST available redex each step
    (R3 collisions before R1 adjacencies) — this schedule is the reference
    realization; algebra/schedule.py explores the others.

      R1: F(k)+F(k+1) -> F(k+2)
      R3: 2F(k) -> F(k+1)+F(k-2)   (k-2 -> shell 2 when k=3 since F(1)=F(2);
                                     the F(0) product at k=2 is zero and vanishes)

    Returns (canonical dict, events) where each event is a dict with rule,
    site, changed shells, and transient occupancy after the firing.
    """
    M = {k: m for k, m in Z.items() if m}
    ev = []
    while True:
        site = None; rule = None
        for k in sorted(M):
            if M.get(k, 0) >= 2:
                site, rule = k, "R3"; break
        if site is None:
            for k in sorted(M):
                if M.get(k, 0) >= 1 and M.get(k + 1, 0) >= 1:
                    site, rule = k, "R1"; break
        if site is None:
            break
        k = site
        if rule == "R3":
            M[k] -= 2
            M[k + 1] = M.get(k + 1, 0) + 1
            d = k - 2
            changed = [k, k + 1]
            if d >= SHELL_LO:
                M[d] = M.get(d, 0) + 1; changed.append(d)
            elif d == 1:
                M[SHELL_LO] = M.get(SHELL_LO, 0) + 1; changed.append(SHELL_LO)
        else:
            M[k] -= 1; M[k + 1] -= 1
            M[k + 2] = M.get(k + 2, 0) + 1
            changed = [k, k + 1, k + 2]
        M = {kk: m for kk, m in M.items() if m}
        if trace:
            ev.append(dict(rule=rule, site=k, changed=changed,
                           span=max(changed) - min(changed),
                           occupancy=sum(M.values())))
    return M, ev

def compose_masks(a: int, b: int, trace: bool = False):
    """OR-free exact composition of two canonical masks: multiset union then
    canonicalize. Returns (mask, events)."""
    M = {}
    for k in shells_of(a):
        M[k] = M.get(k, 0) + 1
    for k in shells_of(b):
        M[k] = M.get(k, 0) + 1
    C, ev = canonicalize(M, trace)
    return mask_of(C.keys()), ev
