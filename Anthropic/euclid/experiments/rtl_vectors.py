"""Book XVIII: golden vectors from the mathematical oracle -> RTL testbench."""
import os, random, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from euclid.algebra.zeckendorf import canonicalize, shells_of, mask_of
from euclid.algebra.fold import fibcode
import numpy as np
from euclid.tensor.canonical import canonicalize_batch

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "rtl", "vectors", "golden.txt")

def can_firings(mask):
    """Firings under the highest-pair schedule (matches the RTL exactly)."""
    w = np.array([mask], dtype=np.uint64)
    n = 0
    one = np.uint64(1)
    while True:
        pairs = w & (w >> one)
        if not pairs.any():
            break
        p = pairs[0]
        for s in (1, 2, 4, 8, 16, 32):
            p = p | (p >> np.uint64(s))
        hi = p ^ (p >> one)
        w[0] = (w[0] & ~(hi | (hi << one))) | (hi << np.uint64(2))
        n += 1
    return int(w[0]), n

def main():
    random.seed(77)
    lines = []
    for _ in range(120):                                  # canonicalizer
        m = 0
        for _ in range(random.randrange(1, 10)):
            m |= 1 << random.randrange(0, 44)
        fix, n = can_firings(m)
        ref, _ = canonicalize({k: 1 for k in shells_of(m)})
        assert fix == mask_of(ref.keys())
        lines.append(f"CAN {m:016x} {fix:016x} {n}")
    for _ in range(60):                                   # fold_append
        tape = random.getrandbits(180)
        ln = random.randrange(0, 200)
        t = random.randrange(0, 50257)
        cb, cl = fibcode(t)
        exp = (tape | (cb << ln)) & ((1 << 256) - 1)
        lines.append(f"FLD {tape:064x} {ln} {cb:08x} {cl} {exp:064x} {ln + cl}")
    for _ in range(80):                                   # resolver
        lanes = []
        for i in range(8):
            v = random.random() < 0.8
            lanes.append((1 if v else 0, random.randrange(1, 400),
                          random.randrange(0, 30), random.randrange(0, 50257)))
        keys = [((~c & 0xFFFF) << 25 | d << 17 | t) if v else (1 << 41) - 1
                for v, c, d, t in lanes]
        win = min(range(8), key=lambda i: (keys[i], i))
        valid = sum(v << i for i, (v, c, d, t) in enumerate(lanes))
        cnt = 0; dst = 0; tid = 0
        for i, (v, c, d, t) in enumerate(lanes):
            cnt |= c << (16 * i); dst |= d << (8 * i); tid |= t << (17 * i)
        lines.append(f"RSV {valid:02x} {cnt >> 64:016x} {cnt & (1<<64)-1:016x} "
                     f"{dst:016x} {win} {tid >> 68:017x} {tid & (1<<68)-1:017x}")
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    open(OUT, "w").write("\n".join(lines) + "\n")
    print(f"wrote {len(lines)} vectors")

if __name__ == "__main__":
    main()
