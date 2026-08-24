"""euclid.tensor.diskmemory — the hash-free memory at corpus scale (Book XXI-B).

TensorMemory holds every order-k table in RAM and builds each with one
lexsort. Measured: 170 bytes per training token at K=3, and a build peak
about 2.4x the final size. That puts a 7 GB machine at roughly 38M tokens —
a ceiling set by the machine, not by the mathematics.

This realization removes the ceiling by partitioning instead of by hashing.

  PARTITION.  Rows are dealt into P buckets by the LOW bits of the fold word,
              b = klo & (P-1). This is a radix partition, not a hash: no
              mixing function is applied and no key is transformed. Bucket
              membership is a property of the address itself.
  SORT.       Each bucket is sorted and run-length aggregated independently,
              in RAM, one at a time. Peak RAM is one bucket, not one corpus.
  SEARCH.     Lookup computes the same b from the query key and binary
              searches inside that bucket, exactly as TensorMemory searches
              inside its single sorted array.

Correctness follows from a one-line argument: equal keys have equal low bits,
so every occurrence of a key lands in the same bucket, so the per-bucket
aggregate IS the global aggregate for that key. Parity with TensorMemory is
tested rather than asserted (tests/test_diskmemory.py).

Compact row: khi u16 (fold words at K<=3 are under 2^80, so khi < 2^16 —
checked, not assumed), klo u64, nxt u16, cnt u32 = 16 bytes.
"""
import os
import numpy as np
from .fold import fold_windows

# Scratch policy is a CONFIGURATION, not a fallback. remove_runs=True deletes
# each run file once its bucket is aggregated, trading a delete capability for
# a small disk footprint. remove_runs=False keeps them, trading disk for a host
# that cannot unlink. Whichever is chosen, it is chosen once, up front, and the
# builder reports the bytes it leaves behind. There is no silent second path:
# truncation was considered and rejected, because a zero-length run file is
# indistinguishable from a finished one and a half-freed index would look
# complete.


ROW = np.dtype([("khi", "<u2"), ("klo", "<u8"), ("nxt", "<u2"), ("cnt", "<u4")])
KEY = np.dtype([("khi", "<u2"), ("klo", "<u8"), ("nxt", "<u2")])


def _aggregate(khi, klo, nxt, cnt):
    """Sort by (khi, klo, nxt) and sum counts over identical rows."""
    order = np.lexsort((nxt, klo, khi))
    khi, klo, nxt, cnt = khi[order], klo[order], nxt[order], cnt[order]
    same = np.zeros(len(klo), dtype=bool)
    same[1:] = ((klo[1:] == klo[:-1]) & (khi[1:] == khi[:-1]) & (nxt[1:] == nxt[:-1]))
    starts = np.flatnonzero(~same)
    ends = np.append(starts[1:], len(klo))
    csum = np.concatenate(([0], np.cumsum(cnt, dtype=np.int64)))
    return khi[starts], klo[starts], nxt[starts], (csum[ends] - csum[starts])


class DiskTensorMemory:
    def __init__(self, K=3, path="/tmp/dtm", buckets=256, block=4_000_000,
                 compress=False, remove_runs=True):
        self.K, self.P, self.block = K, buckets, block
        self.path = path
        self.compress = compress          # finalize straight into packed form
        self.remove_runs = remove_runs    # see the scratch policy note above
        self.scratch_bytes = 0
        os.makedirs(path, exist_ok=True)
        self.orders = {}
        self.n_tokens = 0
        self.bytes_on_disk = 0

    def _run_path(self, k, b):
        return os.path.join(self.path, f"k{k}_b{b:03d}.run")

    def _fin_path(self, k, b):
        return os.path.join(self.path, f"k{k}_b{b:03d}.fin")

    # ------------------------------------------------------------- build
    def build(self, ids_mm, N):
        """ids_mm: a memmapped uint16 id array. Streams the first N tokens."""
        K, P, B = self.K, self.P, self.block
        for k in range(1, K + 1):
            for b in range(P):
                fp = self._run_path(k, b)
                if not os.path.exists(fp):
                    continue
                if self.remove_runs:
                    os.remove(fp)
                else:
                    raise RuntimeError(
                        f"stale run file {fp} and remove_runs=False: give this "
                        "rung an empty directory of its own")
        start = 0
        while start < N:
            stop = min(start + B, N)
            lead = 0 if start == 0 else K            # overlap so no window is lost
            chunk = np.asarray(ids_mm[max(0, start - lead):stop + 1], dtype=np.int64)
            for k in range(1, K + 1):
                lo, hi, _ = fold_windows(chunk, k)
                pos = np.arange(k - 1, len(chunk) - 1)
                if start > 0:
                    # a window ending at chunk position p has global index
                    # (start - lead) + p, and belongs to THIS block only when
                    # that index is >= start, i.e. p >= lead. The off-by-one
                    # here re-emitted one window per block boundary; the total
                    # count per order is the invariant that caught it.
                    pos = pos[pos >= lead]
                if len(pos) == 0:
                    continue
                khi = hi[pos].astype(np.uint64); klo = lo[pos]
                nxt = chunk[pos + 1]
                assert khi.max() < (1 << 16), "fold word exceeds the compact key"
                a_hi, a_lo, a_nx, a_ct = _aggregate(
                    khi, klo, nxt, np.ones(len(pos), dtype=np.int64))
                bucket = (a_lo & np.uint64(P - 1)).astype(np.int64)
                order = np.argsort(bucket, kind="stable")
                a_hi, a_lo, a_nx, a_ct = (a_hi[order], a_lo[order],
                                          a_nx[order], a_ct[order])
                bnd = np.searchsorted(bucket[order], np.arange(P + 1))
                for b in range(P):
                    s, e = bnd[b], bnd[b + 1]
                    if s == e:
                        continue
                    rows = np.empty(e - s, dtype=ROW)
                    rows["khi"] = a_hi[s:e]; rows["klo"] = a_lo[s:e]
                    rows["nxt"] = a_nx[s:e]; rows["cnt"] = a_ct[s:e]
                    with open(self._run_path(k, b), "ab") as f:
                        rows.tofile(f)
            start = stop
        # ---- finalize: one bucket in RAM at a time
        total = 0
        for k in range(1, K + 1):
            idx = []
            for b in range(P):
                rp = self._run_path(k, b)
                if not os.path.exists(rp) or os.path.getsize(rp) == 0:
                    idx.append((0, 0)); continue
                r = np.fromfile(rp, dtype=ROW)
                khi, klo, nxt, cnt = _aggregate(
                    r["khi"].astype(np.uint64), r["klo"].astype(np.uint64),
                    r["nxt"].astype(np.int64), r["cnt"].astype(np.int64))
                if self.compress:
                    from .packed import compress_bucket, PackedTensorMemory
                    sh = self.P.bit_length() - 1
                    key = PackedTensorMemory.key64(khi, klo, sh)
                    compress_bucket(key, nxt, cnt,
                                    os.path.join(self.path, f"k{k}_b{b:03d}.pk"))
                else:
                    out = np.empty(len(khi), dtype=ROW)
                    out["khi"] = khi; out["klo"] = klo
                    out["nxt"] = nxt; out["cnt"] = cnt
                    out.tofile(self._fin_path(k, b))
                if self.remove_runs:
                    os.remove(rp)
                else:
                    self.scratch_bytes += os.path.getsize(rp)
                idx.append((len(khi), 0)); total += len(khi)
            self.orders[k] = idx
        self.n_tokens = N
        self.entries = total
        ext = ".pk" if self.compress else ".fin"
        self.bytes_on_disk = sum(
            os.path.getsize(os.path.join(self.path, f"k{k}_b{b:03d}{ext}"))
            for k in range(1, self.K + 1) for b in range(self.P)
            if os.path.exists(os.path.join(self.path, f"k{k}_b{b:03d}{ext}")))
        if not self.compress:
            self._open()
        return self

    def _open(self):
        self._mm = {}
        for k in range(1, self.K + 1):
            for b in range(self.P):
                fp = self._fin_path(k, b)
                if os.path.exists(fp) and os.path.getsize(fp):
                    self._mm[(k, b)] = np.memmap(fp, dtype=ROW, mode="r")

    # ------------------------------------------------------------ lookup
    def lookup(self, k, key_lo, key_hi):
        b = int(np.uint64(key_lo) & np.uint64(self.P - 1))
        T = self._mm.get((k, b))
        if T is None:
            return None
        khi = T["khi"]
        lo_i = np.searchsorted(khi, key_hi, side="left")
        hi_i = np.searchsorted(khi, key_hi, side="right")
        if lo_i == hi_i:
            return None
        seg = T["klo"][lo_i:hi_i]
        j0 = lo_i + np.searchsorted(seg, key_lo, side="left")
        j1 = lo_i + np.searchsorted(seg, key_lo, side="right")
        if j0 == j1:
            return None
        return T["nxt"][j0:j1], T["cnt"][j0:j1]
