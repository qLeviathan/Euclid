"""euclid.tensor.memory — the HASH-FREE memory realization (Books VII, XIII).

Keys are sorted (hi, lo) uint64 pairs; retrieval is binary search
(np.searchsorted over a fused order). Semantically identical to the dict
reference — parity-tested — and it is the realization that scales: building
order-k tables for 16M tokens is one lexsort.
"""
import numpy as np
from .fold import fold_windows

class TensorMemory:
    """Per-order sorted key arrays + aligned next-token/count arrays."""
    def __init__(self, K=3):
        self.K = K
        self.orders = {}

    def build(self, ids, K=None):
        K = K or self.K
        ids = np.asarray(ids, dtype=np.int64)
        for k in range(1, K + 1):
            lo, hi, _ = fold_windows(ids, k)
            pos = np.arange(k - 1, len(ids) - 1)          # window ends at i, next at i+1
            klo = lo[pos]; khi = hi[pos]; nxt = ids[pos + 1]
            order = np.lexsort((nxt, klo, khi))
            klo, khi, nxt = klo[order], khi[order], nxt[order]
            # aggregate identical (key,next) runs into counts
            same = np.zeros(len(klo), dtype=bool)
            same[1:] = (klo[1:] == klo[:-1]) & (khi[1:] == khi[:-1]) & (nxt[1:] == nxt[:-1])
            starts = np.flatnonzero(~same)
            counts = np.diff(np.append(starts, len(klo)))
            self.orders[k] = dict(klo=klo[starts], khi=khi[starts],
                                  nxt=nxt[starts], cnt=counts.astype(np.int64))
        self.n_tokens = len(ids)
        return self

    def lookup(self, k, key_lo, key_hi):
        """All (next, count) rows for one key at order k."""
        T = self.orders[k]
        lo_i = np.searchsorted(T["khi"], key_hi, side="left")
        hi_i = np.searchsorted(T["khi"], key_hi, side="right")
        if lo_i == hi_i:
            return None
        s = slice(lo_i, hi_i)
        j0 = lo_i + np.searchsorted(T["klo"][s], key_lo, side="left")
        j1 = lo_i + np.searchsorted(T["klo"][s], key_lo, side="right")
        if j0 == j1:
            return None
        return T["nxt"][j0:j1], T["cnt"][j0:j1]
