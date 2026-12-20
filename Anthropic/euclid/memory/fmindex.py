"""euclid.memory.fmindex — the exact corpus substrate (Tier 2 of the pack).

WHAT THIS REPLACES. The explicit order-1..K continuation tables (memory/
store.py, tensor/diskmemory.py) materialize every context -> continuation
tuple. This module answers the same questions from the corpus itself:

    does this context occur?           count(c)  > 0
    how many times?                    count(c)
    what symbols extend it rightward?  right_extensions(c)  = candidate dict
    what symbols extend it leftward?   left_extensions(c)
    where did the occurrences come    locate(c)             = tape positions
    from?
    is this window novel?              count(c) == 0        (kills train8)

with NO per-order tables and NO cap at order K: any context length is a
query, so the backoff ladder becomes "shorten until the interval is
non-empty" — the same law, without pre-materializing the universe.

DEFINITIONS (each term before use).
  tape T       the token array of record, u16 symbols, length n.
  sentinel     one symbol beyond the largest token id, appended once at the
               end; unique by assertion, never queried.
  SA           the suffix array of T+sentinel: the permutation that sorts
               all suffixes. Built by prefix doubling: ranks are packed two
               to an integer and re-sorted; every step is an exact integer
               sort — no hashing, no floats.
  BWT          bwt[i] = symbol PRECEDING suffix SA[i] (cyclically). The
               classical Burrows-Wheeler transform; Ferragina-Manzini (FM)
               search runs on it.
  wavelet      the BWT stored as 16 BIT-PLANES (u16 symbols, MSB first).
               Each level partitions elements by one bit, zeros before ones,
               stably. rank(symbol, i) is 16 descents, each a POPCOUNT over
               packed 64-bit words with block checkpoints — add, shift,
               popcount: the same primitive family as the RTL fabric.
  C[c]         number of tape symbols strictly smaller than c: the start of
               c's band in suffix order.
  interval     backward search: feeding a pattern last-symbol-first through
               lo = C[c]+rank(c,lo), hi = C[c]+rank(c,hi) yields the SA
               band [lo,hi) of the pattern's occurrences. count = hi - lo.
  bidirection  TWO indices, forward tape and reversed tape. The reverse
               index's BWT over the band of a pattern (fed in FORWARD order)
               holds exactly the symbols FOLLOWING the pattern in the
               forward tape — the resolver's candidate dict, read off by a
               wavelet band-histogram. The forward index gives left
               extensions symmetrically (the reverse-traversal direction).
  locator      SA values sampled every SAMPLE positions, plus a marked
               bitvector; unsampled positions walk LF steps to a sample.
               Exact source spans for provenance at 0.25 B/token.

STORAGE HONESTY. v0 stores PLAIN packed bit-planes: ~2.26 B/token per
direction plus locator. Entropy coding of the planes is a later rung; the
structure is exact either way, and the calibration table measures what is
actually stored. Serialization is explicit sorted/packed integer arrays
under magic CASLOFM1 — no hashing survives to disk.
"""
import os, struct
import numpy as np

BLOCK_BITS = 512                      # checkpoint every 8 words
WORDS_PER_BLOCK = BLOCK_BITS // 64
LEVELS = 16                           # u16 symbols: fixed bit-plane count
SAMPLE = 32                           # locator sampling stride
MAGIC = b"CASLOFM1"


def suffix_array(t):
    """Exact SA by prefix doubling. t: int array, values >= 0.
    The virtual sentinel is rank -1 (shorter suffix sorts first)."""
    t = np.asarray(t, dtype=np.int64)
    n = len(t)
    sa = np.argsort(t, kind="stable")
    r = np.empty(n, dtype=np.int64)
    sv = t[sa]
    r[sa] = np.cumsum(np.concatenate(([0], (sv[1:] != sv[:-1]).astype(np.int64))))
    k = 1
    while int(r[sa[-1]]) != n - 1:
        r2 = np.full(n, -1, dtype=np.int64)
        r2[: n - k] = r[k:]
        key = r * (n + 1) + (r2 + 1)          # exact pack: both in [-1, n)
        sa = np.argsort(key, kind="stable")
        sk = key[sa]
        r[sa] = np.cumsum(np.concatenate(([0], (sk[1:] != sk[:-1]).astype(np.int64))))
        k *= 2
    return sa


def _pack_levels(v):
    """Wavelet build: 16 stable bit-plane partitions of v (int32 copy).
    Returns (bits[16] packed u64 arrays, ckpt[16] block prefix counts, z[16])."""
    n = len(v)
    nw = (n + 63) // 64
    nb = (nw + WORDS_PER_BLOCK - 1) // WORDS_PER_BLOCK
    bits_l, ckpt_l, z_l = [], [], []
    cur = np.asarray(v, dtype=np.int32)
    pos = np.arange(64, dtype=np.uint64)
    for lvl in range(LEVELS):
        b = (cur >> (LEVELS - 1 - lvl)) & 1
        words = np.zeros(nw * 64, dtype=np.uint64)
        words[:n] = b.astype(np.uint64)
        words = (words.reshape(nw, 64) << pos).sum(axis=1, dtype=np.uint64)
        pad = np.zeros(nb * WORDS_PER_BLOCK, dtype=np.uint64)
        pad[:nw] = words
        blk = np.bitwise_count(pad).reshape(nb, WORDS_PER_BLOCK)\
                .sum(axis=1, dtype=np.uint64)
        ckpt = np.concatenate(([0], np.cumsum(blk)[:-1])).astype(np.uint64)
        zero = b == 0
        z = int(zero.sum())
        cur = np.concatenate([cur[zero], cur[~zero]])
        bits_l.append(words); ckpt_l.append(ckpt); z_l.append(z)
    return bits_l, ckpt_l, z_l


class FMIndex:
    """One direction. Build with FMIndex.build(tape, alphabet); query with
    interval / count / band_symbols / access / locate."""

    def __init__(self, n1, alphabet, C, z, bits, ckpt, mark_words, mark_ckpt,
                 samples):
        self.n1, self.alphabet, self.C = n1, alphabet, C
        self.z, self.bits, self.ckpt = z, bits, ckpt
        self.mark_words, self.mark_ckpt = mark_words, mark_ckpt
        self.samples = samples

    # ------------------------------------------------------------ build
    @staticmethod
    def build(tape, alphabet):
        t = np.asarray(tape)
        assert t.size == 0 or int(t.max()) < alphabet, "sentinel not unique"
        sent = alphabet
        t1 = np.concatenate([t.astype(np.int64), [sent]])
        n1 = len(t1)
        sa = suffix_array(t1)
        bwt = t1[(sa + n1 - 1) % n1].astype(np.int32)
        counts = np.bincount(t1, minlength=alphabet + 1)
        C = np.concatenate(([0], np.cumsum(counts)[:-1])).astype(np.int64)
        bits, ckpt, z = _pack_levels(bwt)
        # locator: SA positions divisible by SAMPLE, marked over SA order
        markb = (sa % SAMPLE == 0)
        nw = (n1 + 63) // 64
        nb = (nw + WORDS_PER_BLOCK - 1) // WORDS_PER_BLOCK
        words = np.zeros(nw * 64, dtype=np.uint64)
        words[:n1] = markb.astype(np.uint64)
        words = (words.reshape(nw, 64)
                 << np.arange(64, dtype=np.uint64)).sum(axis=1, dtype=np.uint64)
        pad = np.zeros(nb * WORDS_PER_BLOCK, dtype=np.uint64)
        pad[:nw] = words
        blk = np.bitwise_count(pad).reshape(nb, WORDS_PER_BLOCK)\
                .sum(axis=1, dtype=np.uint64)
        mark_ckpt = np.concatenate(([0], np.cumsum(blk)[:-1])).astype(np.uint64)
        samples = (sa[markb] // SAMPLE).astype(np.int64)
        order = np.empty(int(markb.sum()), dtype=np.int64)
        order[:] = samples                    # samples[j] = SA value / SAMPLE
        return FMIndex(n1, alphabet, C, z, bits, ckpt, words, mark_ckpt, order)

    # ------------------------------------------------------------ rank
    def _rank1(self, words, ckpt, i):
        """ones in bitvector[0:i) — checkpoint + popcount of the partial block."""
        if i <= 0:
            return 0
        blk = i // BLOCK_BITS
        base = int(ckpt[blk])
        w0 = blk * WORDS_PER_BLOCK
        full = (i - blk * BLOCK_BITS) // 64
        if full:
            base += int(np.bitwise_count(words[w0:w0 + full])
                        .sum(dtype=np.uint64))
        rem = i & 63
        if rem:
            base += int(np.bitwise_count(
                words[w0 + full] & np.uint64((1 << rem) - 1)))
        return base

    def rank(self, c, i):
        """occurrences of symbol c in bwt[0:i) — 16 bit-plane descents."""
        lo, hi = 0, i
        for lvl in range(LEVELS):
            b = (c >> (LEVELS - 1 - lvl)) & 1
            w, ck = self.bits[lvl], self.ckpt[lvl]
            rlo = self._rank1(w, ck, lo)
            rhi = self._rank1(w, ck, hi)
            if b == 0:
                lo, hi = lo - rlo, hi - rhi
            else:
                lo, hi = self.z[lvl] + rlo, self.z[lvl] + rhi
            if lo >= hi:
                return 0 if i else 0
        return hi - lo

    def access(self, i):
        """bwt[i] by descent (used by locate's LF walk)."""
        c = 0
        for lvl in range(LEVELS):
            w, ck = self.bits[lvl], self.ckpt[lvl]
            bit = (int(w[i >> 6]) >> (i & 63)) & 1
            r = self._rank1(w, ck, i)
            c = (c << 1) | bit
            i = (self.z[lvl] + r) if bit else (i - r)
        return c

    # ------------------------------------------------------------ search
    def interval(self, pattern):
        """SA band [lo, hi) of the pattern, fed LAST symbol first."""
        lo, hi = 0, self.n1
        for c in reversed([int(x) for x in pattern]):
            lo = int(self.C[c]) + self.rank(c, lo)
            hi = int(self.C[c]) + self.rank(c, hi)
            if lo >= hi:
                return 0, 0
        return lo, hi

    def count(self, pattern):
        lo, hi = self.interval(pattern)
        return hi - lo

    def band_symbols(self, lo, hi):
        """{symbol: count} over bwt[lo:hi) — wavelet band histogram,
        O(distinct * 16) rank pairs. The sentinel is reported as-is;
        callers exclude it."""
        out = {}
        stack = [(0, lo, hi, 0)]
        while stack:
            lvl, a, b, prefix = stack.pop()
            if a >= b:
                continue
            if lvl == LEVELS:
                out[prefix] = b - a
                continue
            w, ck = self.bits[lvl], self.ckpt[lvl]
            ra, rb = self._rank1(w, ck, a), self._rank1(w, ck, b)
            stack.append((lvl + 1, a - ra, b - rb, prefix << 1))
            stack.append((lvl + 1, self.z[lvl] + ra, self.z[lvl] + rb,
                          (prefix << 1) | 1))
        return out

    def locate(self, lo, hi, limit=8):
        """Tape positions of up to `limit` occurrences in the band —
        LF-walk to the nearest sampled SA value. Exact."""
        out = []
        for i in range(lo, min(hi, lo + limit)):
            steps, j = 0, i
            while True:
                # is j marked?
                bit = (int(self.mark_words[j >> 6]) >> (j & 63)) & 1
                if bit:
                    r = self._rank1(self.mark_words, self.mark_ckpt, j)
                    out.append((int(self.samples[r]) * SAMPLE + steps)
                               % self.n1)
                    break
                c = self.access(j)
                j = int(self.C[c]) + self.rank(c, j)
                steps += 1
        return sorted(out)

    # ------------------------------------------------------------ size
    def component_bytes(self):
        bits_b = sum(a.nbytes for a in self.bits)
        ckpt_b = sum(a.nbytes for a in self.ckpt)
        return dict(wavelet_bits=bits_b, checkpoints=ckpt_b,
                    C_array=self.C.nbytes,
                    locator_marks=self.mark_words.nbytes
                                  + self.mark_ckpt.nbytes,
                    locator_samples=self.samples.nbytes,
                    total=bits_b + ckpt_b + self.C.nbytes
                          + self.mark_words.nbytes + self.mark_ckpt.nbytes
                          + self.samples.nbytes)

    # ------------------------------------------------------------ disk
    def save(self, path):
        with open(path, "wb") as f:
            f.write(MAGIC)
            f.write(struct.pack("<QQ", self.n1, self.alphabet))
            f.write(np.asarray(self.z, dtype=np.int64).tobytes())
            f.write(self.C.tobytes())
            for a in self.bits:
                f.write(struct.pack("<Q", len(a))); f.write(a.tobytes())
            for a in self.ckpt:
                f.write(struct.pack("<Q", len(a))); f.write(a.tobytes())
            f.write(struct.pack("<Q", len(self.mark_words)))
            f.write(self.mark_words.tobytes())
            f.write(struct.pack("<Q", len(self.mark_ckpt)))
            f.write(self.mark_ckpt.tobytes())
            f.write(struct.pack("<Q", len(self.samples)))
            f.write(self.samples.tobytes())
        return os.path.getsize(path)

    @staticmethod
    def load(path):
        with open(path, "rb") as f:
            assert f.read(8) == MAGIC, "bad fm magic"
            n1, alphabet = struct.unpack("<QQ", f.read(16))
            z = list(np.frombuffer(f.read(8 * LEVELS), dtype=np.int64))
            C = np.frombuffer(f.read(8 * (alphabet + 1)), dtype=np.int64)
            bits, ckpt = [], []
            for _ in range(LEVELS):
                (m,) = struct.unpack("<Q", f.read(8))
                bits.append(np.frombuffer(f.read(8 * m), dtype=np.uint64))
            for _ in range(LEVELS):
                (m,) = struct.unpack("<Q", f.read(8))
                ckpt.append(np.frombuffer(f.read(8 * m), dtype=np.uint64))
            (m,) = struct.unpack("<Q", f.read(8))
            mw = np.frombuffer(f.read(8 * m), dtype=np.uint64)
            (m,) = struct.unpack("<Q", f.read(8))
            mc = np.frombuffer(f.read(8 * m), dtype=np.uint64)
            (m,) = struct.unpack("<Q", f.read(8))
            s = np.frombuffer(f.read(8 * m), dtype=np.int64)
        return FMIndex(n1, alphabet, C, [int(x) for x in z], bits, ckpt,
                       mw, mc, s)


class BidirectionalPack:
    """Forward + reverse FM indices over one tape. The resolver's questions:

      count(c)             occurrences of the context in the tape
      right_extensions(c)  {next_symbol: count} — THE candidate dict
      left_extensions(c)   {prev_symbol: count} — the reverse-traversal arm
      novel(window)        count == 0 (replaces the train8 array)
      spans(c)             exact tape positions for provenance
    """

    def __init__(self, fwd: FMIndex, rev: FMIndex, n_tokens: int):
        self.fwd, self.rev, self.n = fwd, rev, n_tokens
        self.sent = fwd.alphabet

    @staticmethod
    def build(tape, alphabet):
        t = np.asarray(tape)
        return BidirectionalPack(FMIndex.build(t, alphabet),
                                 FMIndex.build(t[::-1], alphabet), len(t))

    def count(self, c):
        return self.fwd.count(c)

    def right_extensions(self, c):
        """Occurrences of c followed by y == occurrences of reversed(c) in
        the reversed tape PRECEDED by y == the reverse index's BWT band."""
        lo, hi = self.rev.interval(list(reversed([int(x) for x in c])))
        if lo >= hi:
            return {}
        d = self.rev.band_symbols(lo, hi)
        d.pop(self.sent, None)                 # context at tape end
        return d

    def left_extensions(self, c):
        lo, hi = self.fwd.interval(c)
        if lo >= hi:
            return {}
        d = self.fwd.band_symbols(lo, hi)
        d.pop(self.sent, None)                 # context at tape start
        return d

    def novel(self, window):
        return self.fwd.count(window) == 0

    def spans(self, c, limit=8):
        lo, hi = self.fwd.interval(c)
        return [(p, p + len(c)) for p in self.fwd.locate(lo, hi, limit)]

    def component_bytes(self, tape_bytes):
        f, r = self.fwd.component_bytes(), self.rev.component_bytes()
        return dict(tape=tape_bytes, fm_forward=f, fm_reverse=r,
                    total=tape_bytes + f["total"] + r["total"])


def selfcheck(n=1500, sigma=7, seed_tape=None):
    """Exhaustive brute-force validation on a small tape: counts and both
    extension dicts for every pattern length 1..4 at every position, plus
    located spans. Deterministic tape (no RNG): an integer recurrence."""
    if seed_tape is None:
        t, x = [], 1
        for i in range(n):
            x = (x * 34 + 7) % 97
            t.append(x % sigma)
        t = np.asarray(t, dtype=np.int64)
    else:
        t = np.asarray(seed_tape, dtype=np.int64)
    P = BidirectionalPack.build(t, sigma)
    lst = [int(v) for v in t]
    for L in range(1, 5):
        seen = set()
        for i in range(len(lst) - L + 1):
            pat = tuple(lst[i:i + L])
            if pat in seen:
                continue
            seen.add(pat)
            occ = [j for j in range(len(lst) - L + 1)
                   if tuple(lst[j:j + L]) == pat]
            assert P.count(pat) == len(occ), ("count", pat)
            rd, ld = {}, {}
            for j in occ:
                if j + L < len(lst):
                    rd[lst[j + L]] = rd.get(lst[j + L], 0) + 1
                if j > 0:
                    ld[lst[j - 1]] = ld.get(lst[j - 1], 0) + 1
            assert P.right_extensions(pat) == rd, ("right", pat)
            assert P.left_extensions(pat) == ld, ("left", pat)
        # located spans for one representative pattern per length
        pat = tuple(lst[:L])
        occ = [j for j in range(len(lst) - L + 1)
               if tuple(lst[j:j + L]) == pat]
        got = P.spans(pat, limit=len(occ))
        assert got == [(j, j + L) for j in occ[:len(got)]] or \
               sorted(p for p, _ in got) == sorted(occ)[:len(got)], "spans"
    return True
