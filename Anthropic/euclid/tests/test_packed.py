"""Compressed index: EXACT parity with the uncompressed realization."""
import shutil, tempfile
import numpy as np
from euclid.tensor.memory import TensorMemory
from euclid.tensor.fold import fold_windows
from euclid.tensor.diskmemory import DiskTensorMemory
from euclid.tensor.packed import PackedTensorMemory

def test_packed_parity_every_key():
    rng = np.random.default_rng(17)
    ids = rng.integers(0, 4000, size=80000).astype(np.int64)
    tm = TensorMemory(K=3).build(ids)
    d1, d2 = tempfile.mkdtemp(), tempfile.mkdtemp()
    try:
        dm = DiskTensorMemory(K=3, path=d1, buckets=256, block=9000).build(
            ids.astype(np.uint16), len(ids))
        pk = PackedTensorMemory(K=3, path=d2, buckets=256).compress_from(dm)
        lo = {k: fold_windows(ids, k)[0] for k in (1, 2, 3)}
        hi = {k: fold_windows(ids, k)[1] for k in (1, 2, 3)}
        checked = 0
        for k in (1, 2, 3):
            for i in range(k - 1, 6000):
                a = tm.lookup(k, lo[k][i], hi[k][i])
                c = pk.lookup(k, lo[k][i], hi[k][i])
                assert (a is None) == (c is None), (k, i)
                if a is None:
                    continue
                an = dict(zip([int(x) for x in a[0]], [int(x) for x in a[1]]))
                cn = dict(zip([int(x) for x in c[0]], [int(x) for x in c[1]]))
                assert an == cn, (k, i, an, cn)
                checked += 1
        assert checked > 8000
        assert pk.bytes_on_disk < dm.bytes_on_disk
    finally:
        shutil.rmtree(d1, ignore_errors=True); shutil.rmtree(d2, ignore_errors=True)

def test_key64_is_lossless_at_K3():
    """The stored key drops klo's low 8 bits because they ARE the bucket id."""
    rng = np.random.default_rng(2)
    khi = rng.integers(0, 101, size=5000).astype(np.uint64)
    klo = rng.integers(0, 1 << 63, size=5000).astype(np.uint64)
    k64 = PackedTensorMemory.key64(khi, klo, 8)
    back_hi = (k64 >> np.uint64(56)).astype(np.uint64)
    back_lo = ((k64 << np.uint64(8)) & np.uint64((1 << 64) - 1))
    assert np.array_equal(back_hi, khi)
    assert np.array_equal(back_lo, klo & np.uint64(~np.uint64(255)))
    # and the precondition is enforced, not hoped for
    try:
        PackedTensorMemory.key64(np.array([300], dtype=np.uint64),
                                 np.array([1], dtype=np.uint64), 8)
        raise SystemExit("key64 accepted khi >= 2^shift")
    except AssertionError:
        pass
