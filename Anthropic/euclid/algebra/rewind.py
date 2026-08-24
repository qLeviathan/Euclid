"""euclid.algebra.rewind — reverse traversal of the packed frame sequence.

DEFINITIONS (variables first, as everywhere from here on).

  t        a token id, t >= 0
  v        its encoded value, v = t + 1
  frame    the variable-length record encoding one token:
           the canonical Zeckendorf payload of v, then one boundary bit
  B        the packed sequence: adjacent frames, bit position ascending
           in sequence order — B = [frame_0][frame_1]...[frame_n]
  L        the bit length of B
  p, q     bit positions in B
  R        a maximal run of set bits in B, R = [p, p + r - 1]
  r        the run's length
  SHELL_LO the lowest payload shell (2); payload bit at local offset u
           encodes F(u + SHELL_LO)

The forward decoder recovers frames from low positions to high. This module
shows the same frame boundaries are recoverable locally in reverse, so the
packed sequence supports a bidirectional cursor with no side token list.

PROPOSITION R1 — frame boundaries are locally identifiable.

Let R = [p, p + r - 1] be a maximal run of set bits in B. Then

  (a) if r >= 2, p is the highest payload bit of some frame;
  (b) boundary bits within R occur exactly at the odd offsets
      p + 1, p + 3, p + 5, ...;
  (c) r = 1 exactly when R is one isolated payload bit;
  (d) runs extend past three bits only through consecutive encodings of
      token id 0, whose complete frame is '11'.

Proof. A frame's highest payload bit and its boundary bit are adjacent by
construction, and canonical form forbids adjacent payload bits, so the
position below a highest payload bit is clear: a run of length >= 2 can
begin only at a highest payload bit, giving (a), and its second bit is a
boundary. A run continues past a boundary only when the next frame's lowest
payload bit (shell SHELL_LO) is set; the payload bit above that one is then
clear by canonicity unless the next frame IS '11' — the id-0 frame — which
contributes payload+boundary and extends the run by exactly two, giving (b)
and (d). A solitary set bit has clear neighbours on both sides, so it is a
payload bit that is neither a highest payload bit (its boundary would abut)
nor a boundary (its payload would abut), giving (c). QED

COROLLARY. Decoding the final k tokens costs work proportional to the
encoded size of those k frames, not to |B|. The corollary holds at the WORD
level only for a limb-addressable view of B; a Python big integer pays
O(|B|) per shift, so LimbCursor below is the realization that delivers the
bound, and the big-int functions are the readable reference.
"""
import numpy as np
from .fibonacci import F
from .zeckendorf import SHELL_LO


def _run_start(bits: int, pos: int) -> int:
    """Lowest position of the maximal set-bit run containing `pos`."""
    p = pos
    while p >= 1 and (bits >> (p - 1)) & 1:
        p -= 1
    return p


def previous_boundary(bits: int, end: int):
    """Boundary bit of the frame preceding the frame that ends at `end`."""
    p = _run_start(bits, end)
    if end - p >= 3:
        # Only consecutive id-0 frames sustain a run this long (R1 d):
        # each occupies exactly two bits, so step back one whole frame.
        return end - 2
    q = p - 2
    while q >= 0:
        if (bits >> q) & 1:
            run_start = _run_start(bits, q)
            run_length = q - run_start + 1
            if run_length >= 2:
                # Highest boundary position in this run (R1 b): boundaries
                # sit at odd offsets, so the last one is at length-1 when
                # the run ends on a boundary and length-2 when it ends on
                # the next frame's lowest payload bit.
                return run_start + (run_length - 1
                                    if run_length % 2 == 0
                                    else run_length - 2)
            q = run_start - 2            # isolated payload bit: keep looking
        else:
            q -= 1
    return None


def frame_span(bits: int, end: int):
    """(start, previous_end) for the frame ending at `end`."""
    previous_end = previous_boundary(bits, end)
    start = 0 if previous_end is None else previous_end + 1
    return start, previous_end


def decode_frame(bits: int, start: int, end: int) -> int:
    """One frame -> its token id. Payload occupies [start, end); the
    boundary bit at `end` carries no value."""
    value = 0
    for local in range(end - start):
        if (bits >> (start + local)) & 1:
            value += F(local + SHELL_LO)
    return value - 1


def last_k(bits: int, length: int, k: int):
    """The final k tokens, decoded directly from the packed sequence."""
    out = []
    end = length - 1
    while k > 0 and end is not None and end >= 1:
        start, previous_end = frame_span(bits, end)
        out.append(decode_frame(bits, start, end))
        end = previous_end
        k -= 1
    out.reverse()
    return out


def reverse_decode(bits: int, length: int):
    """Decode the complete packed sequence by reverse traversal alone."""
    return last_k(bits, length, length)


def pop_last(bits: int, length: int):
    """Remove the final frame; return (new_bits, new_length). The tentative-
    append primitive: a candidate frame can be appended, evaluated, and
    removed without reconstructing anything before it."""
    start, _ = frame_span(bits, length - 1)
    return bits & ((1 << start) - 1), start


class LimbCursor:
    """The realization that delivers the corollary's cost bound.

    B is held as little-endian 64-bit limbs, so one bit probe is one word
    probe and stepping back one frame touches only that frame's words. The
    one-time conversion from the big integer costs O(|B|) and is amortized
    over every subsequent cursor operation.

      cur = LimbCursor(bits, length)
      cur.last_k(16)     -> final 16 token ids, O(sum of their frame bits)
      cur.pop()          -> drop the final frame in O(its frame bits)
      cur.append(t)      -> append one frame in O(its frame bits)
    """

    __slots__ = ("limbs", "length")

    def __init__(self, bits: int, length: int, capacity_hint: int = 0):
        words = max((length + 63) // 64, (capacity_hint + 63) // 64, 1)
        self.limbs = np.zeros(words + 2, dtype=np.uint64)
        b = bits
        i = 0
        M = (1 << 64) - 1
        while b:
            self.limbs[i] = b & M
            b >>= 64
            i += 1
        self.length = length

    def _bit(self, p: int) -> int:
        return int(self.limbs[p >> 6] >> np.uint64(p & 63)) & 1

    def _set(self, p: int):
        w = p >> 6
        if w >= len(self.limbs):
            self.limbs = np.concatenate(
                [self.limbs, np.zeros(len(self.limbs), dtype=np.uint64)])
        self.limbs[w] |= np.uint64(1) << np.uint64(p & 63)

    def _clear_from(self, p: int):
        w = p >> 6
        keep = np.uint64((1 << (p & 63)) - 1)
        self.limbs[w] &= keep
        self.limbs[w + 1:] = 0

    def _run_start(self, pos: int) -> int:
        p = pos
        while p >= 1 and self._bit(p - 1):
            p -= 1
        return p

    def previous_boundary(self, end: int):
        p = self._run_start(end)
        if end - p >= 3:
            return end - 2
        q = p - 2
        while q >= 0:
            if self._bit(q):
                rs = self._run_start(q)
                rl = q - rs + 1
                if rl >= 2:
                    return rs + (rl - 1 if rl % 2 == 0 else rl - 2)
                q = rs - 2
            else:
                q -= 1
        return None

    def last_k(self, k: int):
        out = []
        end = self.length - 1
        while k > 0 and end is not None and end >= 1:
            pe = self.previous_boundary(end)
            start = 0 if pe is None else pe + 1
            value = 0
            for local in range(end - start):
                if self._bit(start + local):
                    value += F(local + SHELL_LO)
            out.append(value - 1)
            end = pe
            k -= 1
        out.reverse()
        return out

    def pop(self):
        pe = self.previous_boundary(self.length - 1)
        start = 0 if pe is None else pe + 1
        t = None
        value = 0
        for local in range(self.length - 1 - start):
            if self._bit(start + local):
                value += F(local + SHELL_LO)
        t = value - 1
        self._clear_from(start)
        self.length = start
        return t

    def append(self, t: int):
        from .fold import fibcode
        cb, cl = fibcode(t)
        base = self.length
        while cb:
            low = cb & -cb
            self._set(base + low.bit_length() - 1)
            cb ^= low
        self.length = base + cl
        return self
