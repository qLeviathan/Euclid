"""Parity: the partitioned disk realization equals the in-RAM one, exactly."""
import os, shutil, tempfile
import numpy as np
from euclid.tensor.memory import TensorMemory
from euclid.tensor.fold import fold_windows
from euclid.tensor.diskmemory import DiskTensorMemory

def test_parity_with_tensor_memory():
    rng = np.random.default_rng(3)
    ids = rng.integers(0, 5000, size=60000).astype(np.int64)
    tm = TensorMemory(K=3).build(ids)
    d = tempfile.mkdtemp()
    try:
        dm = DiskTensorMemory(K=3, path=d, buckets=16, block=7000).build(
            ids.astype(np.uint16), len(ids))
        lo = {k: fold_windows(ids, k)[0] for k in (1, 2, 3)}
        hi = {k: fold_windows(ids, k)[1] for k in (1, 2, 3)}
        checked = 0
        for k in (1, 2, 3):
            for i in range(k - 1, 4000):
                a = tm.lookup(k, lo[k][i], hi[k][i])
                b = dm.lookup(k, lo[k][i], hi[k][i])
                assert (a is None) == (b is None)
                if a is None:
                    continue
                an = dict(zip([int(x) for x in a[0]], [int(x) for x in a[1]]))
                bn = dict(zip([int(x) for x in b[0]], [int(x) for x in b[1]]))
                assert an == bn, (k, i, an, bn)
                checked += 1
        assert checked > 5000
    finally:
        shutil.rmtree(d, ignore_errors=True)

def test_block_boundary_windows_not_lost():
    """Every window must be counted exactly once across block boundaries."""
    ids = np.arange(1, 2001, dtype=np.int64) % 97 + 1
    tm = TensorMemory(K=3).build(ids)
    d = tempfile.mkdtemp()
    try:
        dm = DiskTensorMemory(K=3, path=d, buckets=8, block=137).build(
            ids.astype(np.uint16), len(ids))
        for k in (1, 2, 3):
            tot_ref = int(tm.orders[k]["cnt"].sum())
            tot_dsk = sum(int(dm._mm[(k, b)]["cnt"].sum())
                          for b in range(dm.P) if (k, b) in dm._mm)
            assert tot_ref == tot_dsk, (k, tot_ref, tot_dsk)
    finally:
        shutil.rmtree(d, ignore_errors=True)
