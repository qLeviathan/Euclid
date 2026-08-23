import numpy as np, random
from euclid.tensor.dualrail import DualRailBatch
from euclid.algebra.zeckendorf import encode_value, canonicalize, mask_of, shells_of
from euclid.algebra.fibonacci import F, L

def tok(t):
    sh = encode_value(t + 1)
    m = 0
    for k in sh: m |= 1 << (k - 2)
    return m, sum(F(k) for k in sh), sum(L(k) for k in sh)

def test_rails_conserved_random_walks():
    random.seed(51)
    B = 256
    dr = DualRailBatch(B)
    toks = [[random.randrange(0, 50257) for _ in range(B)] for _ in range(40)]
    for row in toks:
        m, f, l = zip(*(tok(t) for t in row))
        dr.deposit(np.array(m, dtype=np.uint64), np.array(f), np.array(l))
        g = dr.gates()
        assert g["all"], g

def test_batch_equals_reference_multiset():
    """Each lane's settled register == the reference canonicalization of its
    token multiset (mass-exact, collisions split, not OR-erased)."""
    random.seed(52)
    B = 64
    dr = DualRailBatch(B)
    lanes = [[] for _ in range(B)]
    for _ in range(12):
        row = [random.randrange(0, 3000) for _ in range(B)]
        for i, t in enumerate(row):
            lanes[i].append(t)
        m, f, l = zip(*(tok(t) for t in row))
        dr.deposit(np.array(m, dtype=np.uint64), np.array(f), np.array(l))
    for i in random.sample(range(B), 16):
        M = {}
        for t in lanes[i]:
            for k in encode_value(t + 1):
                M[k] = M.get(k, 0) + 1
        C, _ = canonicalize(M)
        assert int(dr.w[i]) == mask_of(C.keys())

def test_lane_order_is_immaterial():
    """Schedule/semantic separation at batch level: permuting lanes permutes
    results, byte for byte."""
    random.seed(53)
    B = 128
    rows = [[random.randrange(0, 50257) for _ in range(B)] for _ in range(10)]
    perm = np.random.default_rng(1).permutation(B)
    a = DualRailBatch(B); b = DualRailBatch(B)
    for row in rows:
        m, f, l = zip(*(tok(t) for t in row))
        a.deposit(np.array(m, dtype=np.uint64), np.array(f), np.array(l))
        pm = np.array(m, dtype=np.uint64)[perm]
        b.deposit(pm, np.array(f)[perm], np.array(l)[perm])
    assert np.array_equal(a.w[perm], b.w)
