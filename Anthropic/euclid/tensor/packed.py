"""euclid.tensor.packed — the index in COMPRESSED form, read without inflating.

The uncompressed disk index costs 16 bytes per row and, measured on this
machine, its lookup latency degrades from 0.54 ms at 4M training tokens to
3.5 ms at 32M — not because the search got deeper (binary search is
logarithmic) but because each probe touches cold pages of an ever larger
file. So compression here buys two things at once: bytes on disk, and pages
per probe.

THE FORM. Inside one bucket the rows are already sorted by (key, next). Two
facts about that order are exploited, both exact:

  1. Every row in bucket b has klo & (P-1) == b, so the low log2(P) bits of
     klo are REDUNDANT — they are the file name. The stored key is
         key64 = (khi << (64 - s)) | (klo >> s),   s = log2(P)
     which is lossless exactly when khi < 2^s. At P = 256 that is khi < 256,
     and the measured maximum at K <= 3 is 100.

     COUNTEREXAMPLE KEPT: the first version hard-coded s = 8 while the test
     ran P = 32. Only 5 bits were redundant, 8 were dropped, and distinct
     keys collided into one bucket entry — a lookup returned 91 rows where
     the reference returned 17. The shift is now derived from P and the
     precondition is asserted rather than assumed.
  2. Sorted keys have small successive differences. Store the difference,
     not the value — the same move the tape makes when it writes a token's
     Zeckendorf weight instead of its magnitude.

Each block of 128 rows carries its own byte width: the smallest w such that
every delta in the block fits in w bytes. This is the width-register logic
of the estate applied to the index — a block declares the width its own
contents need, and blocks that hold small numbers pay for small numbers.
Widths are per block, but packing is vectorised by grouping blocks of equal
width, so the build stays a numpy operation rather than a Python loop.

READING. The skip table (one absolute key + one offset + one width per
block) stays uncompressed and in RAM: it is 1/128th of the rows. A lookup
binary-searches the skip table, inflates ONE block, and searches inside it.
Nothing else is decompressed, ever.

PARITY. tests/test_packed.py asserts row-for-row equality with the
uncompressed realization over every key of a corpus, not a sample.
"""
import os
import numpy as np

BS = 128                      # rows per block
MAGIC = b"CASLOPK1"


def _pack_widths(vals, nblocks):
    """Per-block byte width: max bytes needed by any value in the block."""
    v = vals.reshape(nblocks, BS)
    mx = v.max(axis=1)
    w = np.ones(nblocks, dtype=np.int64)
    for b in range(2, 9):
        w = np.where(mx >= (np.uint64(1) << np.uint64(8 * (b - 1))), b, w)
    return w


def _pack(vals, w, nblocks):
    """Vectorised little-endian truncation to per-block byte widths."""
    src = vals.reshape(nblocks, BS).view(np.uint8).reshape(nblocks, BS, 8)
    sizes = w * BS
    starts = np.concatenate(([0], np.cumsum(sizes)[:-1]))
    out = np.zeros(int(sizes.sum()), dtype=np.uint8)
    for width in range(1, 9):
        idx = np.flatnonzero(w == width)
        if not len(idx):
            continue
        chunk = src[idx, :, :width].reshape(len(idx), BS * width)
        dest = (starts[idx][:, None] + np.arange(BS * width)[None, :])
        out[dest.ravel()] = chunk.ravel()
    return out, starts, sizes


def _unpack_block(buf, off, w, n=BS):
    raw = np.frombuffer(buf, dtype=np.uint8, count=n * w, offset=int(off))
    full = np.zeros((n, 8), dtype=np.uint8)
    full[:, :w] = raw.reshape(n, w)
    return full.view(np.uint64).ravel()


def compress_bucket(key64, nxt, cnt, path):
    """key64 ascending (ties broken by nxt). Writes one .pk file."""
    n = len(key64)
    nblocks = (n + BS - 1) // BS
    pad = nblocks * BS - n
    k = np.concatenate([key64, np.full(pad, key64[-1], dtype=np.uint64)])
    x = np.concatenate([nxt.astype(np.uint64), np.zeros(pad, dtype=np.uint64)])
    c = np.concatenate([cnt.astype(np.uint64) - 1, np.zeros(pad, dtype=np.uint64)])
    first = k.reshape(nblocks, BS)[:, 0].copy()
    last = k.reshape(nblocks, BS)[:, -1].copy()
    dk = k.copy()
    dk_blocks = dk.reshape(nblocks, BS)
    dk_blocks[:, 1:] = dk_blocks[:, 1:] - dk_blocks[:, :-1]
    dk_blocks[:, 0] = 0
    wk = _pack_widths(dk, nblocks)
    wx = _pack_widths(x, nblocks)
    wc = _pack_widths(c, nblocks)
    bk, sk, zk = _pack(dk, wk, nblocks)
    bx, sx, zx = _pack(x, wx, nblocks)
    bc, sc, zc = _pack(c, wc, nblocks)
    with open(path, "wb") as f:
        f.write(MAGIC)
        f.write(np.array([n, nblocks, BS], dtype=np.int64).tobytes())
        f.write(first.tobytes())
        f.write(last.tobytes())
        f.write(wk.astype(np.uint8).tobytes())
        f.write(wx.astype(np.uint8).tobytes())
        f.write(wc.astype(np.uint8).tobytes())
        f.write(bk.tobytes()); f.write(bx.tobytes()); f.write(bc.tobytes())
    return os.path.getsize(path)


class PackedBucket:
    """Skip table in RAM (1/128 of the rows); block bodies stay on disk."""

    def __init__(self, path):
        self.buf = np.memmap(path, dtype=np.uint8, mode="r")
        assert bytes(self.buf[:8]) == MAGIC
        n, nb, bs = np.frombuffer(self.buf, dtype=np.int64, count=3, offset=8)
        self.n, self.nb = int(n), int(nb)
        o = 8 + 24
        self.first = np.frombuffer(self.buf, dtype=np.uint64, count=self.nb, offset=o)
        o += 8 * self.nb
        self.last = np.frombuffer(self.buf, dtype=np.uint64, count=self.nb, offset=o)
        o += 8 * self.nb
        self.wk = np.frombuffer(self.buf, dtype=np.uint8, count=self.nb, offset=o); o += self.nb
        self.wx = np.frombuffer(self.buf, dtype=np.uint8, count=self.nb, offset=o); o += self.nb
        self.wc = np.frombuffer(self.buf, dtype=np.uint8, count=self.nb, offset=o); o += self.nb
        self.ok = o
        self.ox = self.ok + int(self.wk.astype(np.int64).sum()) * BS
        self.oc = self.ox + int(self.wx.astype(np.int64).sum()) * BS
        self.sk = np.concatenate(([0], np.cumsum(self.wk.astype(np.int64) * BS)[:-1]))
        self.sx = np.concatenate(([0], np.cumsum(self.wx.astype(np.int64) * BS)[:-1]))
        self.sc = np.concatenate(([0], np.cumsum(self.wc.astype(np.int64) * BS)[:-1]))

    def block(self, b):
        dk = _unpack_block(self.buf, self.ok + self.sk[b], int(self.wk[b]))
        keys = self.first[b] + np.cumsum(dk, dtype=np.uint64)
        nxt = _unpack_block(self.buf, self.ox + self.sx[b], int(self.wx[b]))
        cnt = _unpack_block(self.buf, self.oc + self.sc[b], int(self.wc[b])) + 1
        return keys, nxt, cnt

    def lookup(self, key):
        """A key's rows may straddle block boundaries in BOTH directions, so
        the skip table carries each block's first AND last key. Walking back
        while the previous block ends on this key, then forward while the
        current block ends on it, is what makes the compressed read exact."""
        key = np.uint64(key)
        b = int(np.searchsorted(self.first, key, side="right")) - 1
        if b < 0:
            return None
        while b > 0 and self.last[b - 1] == key:
            b -= 1
        out_n, out_c = [], []
        while b < self.nb and self.first[b] <= key:
            keys, nxt, cnt = self.block(b)
            j0 = int(np.searchsorted(keys, key, side="left"))
            j1 = int(np.searchsorted(keys, key, side="right"))
            if j1 > j0:
                lim = max(0, min(j1, self.n - b * BS))
                if lim > j0:
                    out_n.append(nxt[j0:lim]); out_c.append(cnt[j0:lim])
            if self.last[b] != key:
                break
            b += 1
        if not out_n:
            return None
        return (np.concatenate(out_n).astype(np.int64),
                np.concatenate(out_c).astype(np.int64))


class PackedTensorMemory:
    """Same lookup contract as TensorMemory / DiskTensorMemory."""

    def __init__(self, K=3, path="/tmp/pk", buckets=256):
        assert buckets & (buckets - 1) == 0, "bucket count must be a power of two"
        self.K, self.P, self.path = K, buckets, path
        self.shift = buckets.bit_length() - 1
        self.b = {}
        self.bytes_on_disk = 0

    @staticmethod
    def key64(khi, klo, shift=8):
        sh = np.uint64(shift)
        assert np.all(np.asarray(khi, dtype=np.uint64) < (np.uint64(1) << sh)), (
            "key64 is lossless only when khi < 2^shift; raise the bucket count "
            "or widen the key")
        return (np.uint64(khi) << (np.uint64(64) - sh)) | (np.uint64(klo) >> sh)

    def compress_from(self, dm):
        os.makedirs(self.path, exist_ok=True)
        tot = 0
        for k in range(1, self.K + 1):
            for b in range(self.P):
                T = dm._mm.get((k, b))
                if T is None:
                    continue
                key = self.key64(T["khi"].astype(np.uint64),
                                 T["klo"].astype(np.uint64), self.shift)
                fp = os.path.join(self.path, f"k{k}_b{b:03d}.pk")
                tot += compress_bucket(key, T["nxt"], T["cnt"].astype(np.int64), fp)
        self.bytes_on_disk = tot
        self._open()
        return self

    def _open(self):
        for k in range(1, self.K + 1):
            for b in range(self.P):
                fp = os.path.join(self.path, f"k{k}_b{b:03d}.pk")
                if os.path.exists(fp):
                    self.b[(k, b)] = PackedBucket(fp)

    def lookup(self, k, key_lo, key_hi):
        b = int(np.uint64(key_lo) & np.uint64(self.P - 1))
        pb = self.b.get((k, b))
        if pb is None:
            return None
        return pb.lookup(self.key64(key_hi, key_lo, self.shift))
