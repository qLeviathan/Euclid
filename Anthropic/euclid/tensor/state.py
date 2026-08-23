"""euclid.tensor.state — packed bitplane batches (Book XIII).

A batch of canonical registers is [batch] uint64 (W<=64 shells packed,
bit i = shell i+2). Candidate grids are [batch, cand] uint64. All ops are
integer numpy; no float enters any semantic path.
"""
import numpy as np

def pack_shell_lists(lists):
    out = np.zeros(len(lists), dtype=np.uint64)
    for i, sh in enumerate(lists):
        m = 0
        for k in sh:
            m |= 1 << (k - 2)
        out[i] = m
    return out

def popcount(a):
    return np.bitwise_count(a)
