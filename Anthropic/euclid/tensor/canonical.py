"""euclid.tensor.canonical — batched cascade to fixpoint.

Same schedule as the reference sweep restricted to 0/1 states + one injected
bit (the generation path): repeatedly resolve the LOWEST adjacent pair per
lane. Terminates in <= W passes; differential-tested against the reference.
"""
import numpy as np

def _highest_bit(p):
    """Isolate the highest set bit per lane (fill-down then edge)."""
    for s in (1, 2, 4, 8, 16, 32):
        p = p | (p >> np.uint64(s))
    return p ^ (p >> np.uint64(1))

def canonicalize_batch(words):
    """words: uint64 [n] with possible adjacent-1 pairs (the OR/inject path).

    SCHEDULE THEOREM (Book XVII, applied): fire the HIGHEST adjacent pair.
    Its landing site k+2 is provably empty — if it were set, (k+1,k+2) would
    be a higher pair — so a 0/1 register never needs a multiplicity counter.
    Confluence (tested in test_schedule) guarantees the fixpoint equals the
    reference schedule's. This is why the RTL canonicalizer carries no
    collision plane on this path."""
    w = words.copy()
    one = np.uint64(1)
    for _ in range(70):
        pairs = w & (w >> one)
        if not pairs.any():
            break
        hi = _highest_bit(pairs)
        act = pairs != 0
        w = np.where(act, (w & ~(hi | (hi << one))) | (hi << np.uint64(2)), w)
    return w

def inject(words, masks):
    """OR-inject a token mask then canonicalize. The register commit path."""
    return canonicalize_batch(words | masks)
