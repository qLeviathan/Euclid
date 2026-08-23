"""euclid.tensor.fold — batched fibcode/fold over id arrays.

Codes are precomputed per vocabulary id (bits<=64 for gpt2 ids: top shell 24
-> code length <= 24). fold windows of order k<=8 pack into uint128 carried as
two uint64 planes (lo, hi)."""
import numpy as np
from ..algebra.fold import fibcode

_CODE = None
def code_tables(vocab=50257):
    global _CODE
    if _CODE is None:
        bits = np.zeros(vocab, dtype=np.uint64)
        ln = np.zeros(vocab, dtype=np.uint8)
        for t in range(vocab):
            b, l = fibcode(t)
            bits[t] = b; ln[t] = l
        _CODE = (bits, ln)
    return _CODE

def fold_windows(ids, k):
    """ids: int array [n]. Returns (lo, hi, ln) uint64/uint64/uint16 arrays of
    the fold word of ids[i-k+1..i] for each i >= k-1 (aligned to i)."""
    bits, ln = code_tables(int(ids.max()) + 1 if len(ids) else 1)
    n = len(ids)
    lo = np.zeros(n, dtype=np.uint64); hi = np.zeros(n, dtype=np.uint64)
    tl = np.zeros(n, dtype=np.uint16)
    for j in range(k):                        # prepend walk, vectorised over i
        idx = ids[k - 1 - j:n - j]
        cb = bits[idx]; cl = ln[idx].astype(np.uint64)
        sl = np.arange(k - 1, n) * 0 + 0      # target rows i = k-1..n-1
        rows = slice(k - 1, n)
        # shift existing word left by cl then OR the earlier code at the bottom
        l = lo[rows]; h = hi[rows]
        h = np.where(cl < 64, (h << cl) | (l >> (np.uint64(64) - cl)), l << (cl - np.uint64(64)))
        l = np.where(cl < 64, l << cl, np.uint64(0))
        lo[rows] = l | cb
        hi[rows] = h
        tl[rows] = tl[rows] + ln[idx]
    return lo, hi, tl
