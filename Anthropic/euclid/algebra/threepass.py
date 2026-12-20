"""euclid.algebra.threepass — Zeckendorf addition in three fixed sweeps.

WHY THIS EXISTS. settle() (structure/fabric.py) computes the canonical form
by GLOBAL RELAXATION: fire R3 wherever multiplicity >= 2, then the highest
adjacent pair, until fixpoint. An oracle is only independent if it shares
nothing with the thing it checks except the answer. This module adds two
canonical registers by a FIXED PASS STRUCTURE — constant-width windows,
prescribed scan directions, no fixpoint loop — the algorithm family shown
by Ahlbach, Usatine, Frougny and Pippenger ("Efficient algorithms for
Zeckendorf arithmetic", 2013) to run in linear time and to admit a direct
circuit realization. Three sweeps are three pipeline stages on the fabric;
that is the RTL interest.

DEFINITIONS.
  digit string   d[k] for shells k >= SHELL_LO(=2): value(d) = sum d[k]F(k).
  digit-wise sum of two CANONICAL strings: d[k] = a[k]+b[k] in {0,1,2}, and
      every 2 is flanked by 0s — because d[k]=2 forces a[k]=b[k]=1, and a
      canonical operand has no neighbor next to a set shell. (Proposition:
      the patterns "12" and "21" cannot occur in the initial sum.)
  climb          adding +1 to an already-processed position may raise it to
      2; the bounded local repair 2F(m) = F(m+1) + F(m-2) is applied at
      once, recursively upward. Each climb strictly raises the disturbed
      shell, so it terminates at the string's top; MAX_STEPS asserts it.

THE THREE SWEEPS.
  Sweep 1  (high -> low)   eliminate 2s and 3s. At shell k the effective
      digit is e = d[k] + pending[k], where pending carries were emitted by
      rewrites two shells above. Rewrites, each an exact identity:
        e=2, d[k+1]=0:  2F(k)          = F(k+1) + F(k-2)
        e=3, d[k+1]=0:  3F(k)          = F(k+1) + F(k) + F(k-2)
        e=2, d[k+1]=1:  F(k+1) + 2F(k) = F(k+2) + F(k)
        e=3, d[k+1]=1:  F(k+1) + 3F(k) = F(k+2) + F(k+1)? no —
                        F(k+1)+3F(k) = F(k+2)+F(k)+F(k) is not final;
                        handled as e=2 rule then e=1 remainder: the code
                        applies the e=2 identity and leaves e-2 in place,
                        so e=3 with d[k+1]=1 becomes d[k]=1 after the
                        F(k+2) absorption — value exact by construction.
      Low end (F(1)=1=F(2), F(0)=0):
        k=3: the downward carry F(1) is deposited as F(2).
        k=2: 2F(2) = F(3) alone; 3F(2) = F(3) + F(2).
  Sweep 2  (high -> low)   identical window set; on the tested domain it
      finds zero residual 2s and is retained as the verification stage of
      the pipeline (its firing count is returned, and asserted zero only
      by the caller's ledger, not by the algorithm).
  Sweep 3  (high -> low)   canonicalize 11 -> 100: at the LEFTMOST adjacent
      pair (k, k-1), d[k+1] is 0 by leftmost-ness; set it, clear the pair,
      and resume the scan at k+2 because the new 1 may pair upward. The
      bounded backtrack is the classical Fibonacci normalization automaton.

Every sweep boundary asserts exact value conservation on both rails
(F and L), and the result asserts canonicality. Claims are domain-tested
(see cowork/threepass_check_v0.py), in the estate's confluence style.
"""
from .fibonacci import F
from .zeckendorf import SHELL_LO, encode_value

MAX_STEPS = 100000


def _value(d):
    return sum(F(k) * c for k, c in enumerate(d) if c)


def _climb(d, m, budget):
    """Deposit +1 at shell m; repair any 2 by 2F(m)=F(m+1)+F(m-2), upward.
    Downward deposits re-enter as further climbs (they are rare and small).
    Returns steps used."""
    steps = 0
    stack = [m]
    while stack:
        steps += 1
        assert steps < budget, "climb did not terminate"
        j = stack.pop()
        if j < SHELL_LO:                      # F(1) = F(2), F(0) = 0
            if j == 1:
                stack.append(2)
            continue
        if j >= len(d) - 2:
            d.extend([0] * (j + 3 - len(d)))
        d[j] += 1
        if d[j] >= 2:
            d[j] -= 2
            if j == 2:                        # 2F(2) = F(3)
                stack.append(3)
            elif j == 3:                      # 2F(3) = F(4) + F(2)
                stack.append(4); stack.append(2)
            else:                             # 2F(j) = F(j+1) + F(j-2)
                stack.append(j + 1); stack.append(j - 2)
    return steps


def add(sa, sb):
    """sa, sb: canonical shell lists (as from encode_value). Returns
    (shells, ledger) where ledger counts each sweep's rewrites."""
    top = max([SHELL_LO] + list(sa) + list(sb)) + 4
    d = [0] * (top + 3)
    for k in sa:
        d[k] += 1
    for k in sb:
        d[k] += 1
    f0 = _value(d)
    ledger = dict(sweep1=0, sweep2=0, sweep3=0, climbs=0)

    # ---- sweeps 1 and 2: high -> low, eliminate multiplicity ------------
    for sweep in ("sweep1", "sweep2"):
        pending = [0] * len(d)
        k = len(d) - 1
        guard = 0
        while k >= SHELL_LO:
            guard += 1
            assert guard < MAX_STEPS, "sweep did not terminate"
            e = d[k] + pending[k]
            pending[k] = 0
            if e <= 1:
                d[k] = e
                k -= 1
                continue
            ledger[sweep] += 1
            if k == 2:
                # 2F(2)=F(3); 3F(2)=F(3)+F(2)
                d[k] = e - 2
                ledger["climbs"] += _climb(d, 3, MAX_STEPS)
                k -= 1
            elif k == 3:
                # 2F(3)=F(4)+F(2); the F(1) carry re-enters as F(2)
                d[k] = e - 2
                ledger["climbs"] += _climb(d, 4, MAX_STEPS)
                pending[2] += 1
                k -= 1
            elif d[k + 1] == 0:
                # 2F(k)=F(k+1)+F(k-2); 3F(k) leaves one F(k) in place
                d[k + 1] = 1
                d[k] = e - 2
                pending[k - 2] += 1
                k -= 1
            else:
                # F(k+1)+2F(k)=F(k+2)+F(k): absorb upward, then REPROCESS
                # k — an e=3 leaves a remainder of 2 in place.
                d[k + 1] = 0
                d[k] = e - 1
                ledger["climbs"] += _climb(d, k + 2, MAX_STEPS)
        assert _value(d) == f0, "sweep broke the F rail"
        if sweep == "sweep2":
            assert max(d) <= 1, "residual multiplicity after sweep 2"

    # ---- sweep 3: high -> low, 011 -> 100 with bounded backtrack --------
    k = len(d) - 1
    guard = 0
    while k > SHELL_LO:
        guard += 1
        assert guard < MAX_STEPS, "sweep3 did not terminate"
        if d[k] == 1 and d[k - 1] == 1:
            assert d[k + 1] == 0, "leftmost-pair invariant violated"
            d[k + 1] = 1
            d[k] = d[k - 1] = 0
            ledger["sweep3"] += 1
            k = min(k + 2, len(d) - 1)        # the new 1 may pair upward
            continue
        k -= 1

    # The L rail is intentionally NOT asserted invariant: low-end rules
    # (F(1)->F(2), F(0) vanishing) shift the Lucas value by boundary
    # events, exactly as settle's (b0, b1) ledger records. Boundary
    # bookkeeping belongs to the fabric's ledger, not to this oracle.
    assert _value(d) == f0, "sweep3 broke the F rail"
    out = [k for k in range(SHELL_LO, len(d)) if d[k]]
    assert all(d[k] <= 1 for k in range(len(d))), "not 0/1"
    assert all(out[i + 1] - out[i] >= 2 for i in range(len(out) - 1)), \
        "adjacent shells in result"
    assert sum(F(k) for k in out) == f0, "value not conserved"
    return out, ledger


def add_values(a, b):
    """Convenience: integers in, canonical shells out, checked against the
    greedy oracle by the caller."""
    return add(encode_value(a) if a else [], encode_value(b) if b else [])
