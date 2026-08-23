"""euclid.tensor.dualrail — batched carry/split on dual-rail states.

STRUCTURE (the reason this scales):
  * carry (R1) and split (R3) are local bit rewrites with no cross-lane
    dependence: B states = B uint64 lanes advancing under one instruction
    stream. The highest-pair schedule keeps lanes multiplicity-free.
  * BOTH rails obey BOTH rules — L satisfies the same recurrence as F — so
    Sum-F and Sum-L are conserved exactly by every firing. Two integer
    checksums per lane audit the whole cascade with no hashing.
  * The lattice floor is where the rails part company:
        k=2 split: the F(0) product is 0 (F-invisible) but drops L(0)=2
        k=3 split: F(1)=F(2) so the remap is F-invisible, but L(2)-L(1)=+2
    The L-rail sees boundary traffic the F-rail cannot. Each lane carries
    two event counters; the exact gate is
        Sum L(bits) == L_deposited - 2*b0_drops + 2*b1_remaps
        Sum F(bits) == F_deposited                       (always)
  * At any settled state the focus identity is a third, per-state witness:
        5 * Sum F(bits) == Sum over set k of [L(k-1) + L(k+1)]
"""
import numpy as np
from ..algebra.fibonacci import F, L

W = 64
FTAB = np.array([F(k + 2) for k in range(W)], dtype=np.int64)       # bit i = shell i+2
LTAB = np.array([L(k + 2) for k in range(W)], dtype=np.int64)
FOCTAB = np.array([L(k + 1) + L(k + 3) for k in range(W)], dtype=np.int64)

def _hi(p):
    for s in (1, 2, 4, 8, 16, 32):
        p = p | (p >> np.uint64(s))
    return p ^ (p >> np.uint64(1))

class DualRailBatch:
    """B lanes of (3-plane multiplicity counter, F-sum, L-sum, boundary counters).

    The register is c0,c1,c2 uint64 planes: a per-position binary counter
    (0..7). CLAUDE.md's own requirement — "state representation must support
    transient multiplicity > 2 if R1 + R3 fire in the same cascade step" —
    realized as plane arithmetic, so R3 fires at EVERY collided position of
    every lane simultaneously with exact adds and borrows."""
    def __init__(self, B):
        self.c0 = np.zeros(B, dtype=np.uint64)
        self.c1 = np.zeros(B, dtype=np.uint64)
        self.c2 = np.zeros(B, dtype=np.uint64)
        self.fsum = np.zeros(B, dtype=np.int64)
        self.lsum = np.zeros(B, dtype=np.int64)
        self.b0 = np.zeros(B, dtype=np.int64)     # k=2 splits: L(0)=2 dropped
        self.b1 = np.zeros(B, dtype=np.int64)     # k=3 splits: +2 L remap
        self.carries = np.zeros(B, dtype=np.int64)
        self.splits = np.zeros(B, dtype=np.int64)

    # ---- plane arithmetic (exact, asserts on overflow) ----
    def _add(self, m):
        car = self.c0 & m
        self.c0 ^= m
        car2 = self.c1 & car
        self.c1 ^= car
        assert not (self.c2 & car2).any(), "counter overflow"
        self.c2 ^= car2

    def _sub(self, m):
        bor = m & ~self.c0
        self.c0 ^= m
        bor2 = bor & ~self.c1
        self.c1 ^= bor
        assert not (bor2 & ~self.c2).any(), "counter underflow"
        self.c2 ^= bor2

    def occ(self):
        return self.c0 | self.c1 | self.c2

    @property
    def w(self):
        """Settled lanes are 0/1: the mask view."""
        return self.occ()

    def deposit(self, masks, fvals, lvals):
        one = np.uint64(1)
        self.fsum += fvals
        self.lsum += lvals
        self._add(masks.astype(np.uint64))
        for _ in range(400):
            # R3 everywhere: every position with count >= 2 splits once
            ge2 = self.c1 | self.c2
            if ge2.any():
                self.splits += np.bitwise_count(ge2).astype(np.int64)
                self._sub(ge2); self._sub(ge2)            # remove two units
                up = ge2 << one
                down = (ge2 >> np.uint64(2))              # k-2 for k>=4
                bit1 = (ge2 >> one) & one                 # shell 3 -> re-enter shell 2
                bit0 = ge2 & one                          # shell 2 -> F(0)=0 vanishes
                self.b1 += bit1.astype(np.int64)
                self.b0 += bit0.astype(np.int64)
                self._add(up)
                self._add(down)
                self._add(bit1)                           # lands at bit0
                continue
            # R1: one highest adjacent pair per lane per pass (counts all 0/1 here)
            occ = self.c0
            pairs = occ & (occ >> one)
            if not pairs.any():
                break
            hi = _hi(pairs)
            act = (pairs != 0)
            self.carries += act.astype(np.int64)
            self._sub(hi | (hi << one))
            self._add(hi << np.uint64(2))
        return self

    def rail_f(self):
        out = np.zeros(len(self.w), dtype=np.int64)
        for i in range(W):
            out += (((self.w >> np.uint64(i)) & np.uint64(1)).astype(np.int64)) * FTAB[i]
        return out

    def rail_l(self):
        out = np.zeros(len(self.w), dtype=np.int64)
        for i in range(W):
            out += (((self.w >> np.uint64(i)) & np.uint64(1)).astype(np.int64)) * LTAB[i]
        return out

    def focus(self):
        out = np.zeros(len(self.w), dtype=np.int64)
        for i in range(W):
            out += (((self.w >> np.uint64(i)) & np.uint64(1)).astype(np.int64)) * FOCTAB[i]
        return out

    def gates(self):
        """The three exact witnesses, all lanes at once."""
        f_ok = bool(np.array_equal(self.rail_f(), self.fsum))
        l_expect = self.lsum - 2 * self.b0 + 2 * self.b1
        l_ok = bool(np.array_equal(self.rail_l(), l_expect))
        foc_ok = bool(np.array_equal(self.focus(), 5 * self.fsum))
        return dict(f_rail=f_ok, l_rail=l_ok, focus=foc_ok,
                    all=bool(f_ok and l_ok and foc_ok))
