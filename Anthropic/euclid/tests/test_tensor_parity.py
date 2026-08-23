"""Book XVIII at the tensor level: O_reference(x) == O_tensor(x)."""
import numpy as np, random
from euclid.tensor.canonical import canonicalize_batch, inject
from euclid.tensor.fold import fold_windows
from euclid.tensor.memory import TensorMemory
from euclid.algebra.zeckendorf import canonicalize, mask_of, shells_of, encode_value
from euclid.algebra.fold import fold_ordered
from euclid.memory.store import Memory

def test_canonicalize_parity_random():
    random.seed(31)
    words = []
    for _ in range(4000):
        m = 0
        for _ in range(random.randrange(1, 9)):
            m |= 1 << random.randrange(0, 40)
        words.append(m)
    ref = []
    for m in words:
        C, _ = canonicalize({k: 1 for k in shells_of(m)})
        ref.append(mask_of(C.keys()))
    got = canonicalize_batch(np.array(words, dtype=np.uint64))
    assert [int(x) for x in got] == ref

def test_inject_parity_corpus_masks():
    random.seed(32)
    regs = np.zeros(500, dtype=np.uint64)
    for step in range(30):
        toks = [random.randrange(0, 50257) for _ in range(500)]
        masks = np.array([mask_of(encode_value(t + 1)) for t in toks], dtype=np.uint64)
        regs2 = inject(regs, masks)
        for i in random.sample(range(500), 25):
            C, _ = canonicalize({k: 1 for k in
                                 set(shells_of(int(regs[i]))) | set(shells_of(int(masks[i])))})
            assert int(regs2[i]) == mask_of(C.keys())
        regs = regs2

def test_fold_windows_parity():
    random.seed(33)
    ids = np.array([random.randrange(0, 50257) for _ in range(400)])
    for k in (1, 2, 3):
        lo, hi, ln = fold_windows(ids, k)
        for i in random.sample(range(k - 1, 400), 40):
            b, l = fold_ordered(list(ids[i - k + 1:i + 1]))
            assert (b & ((1 << 64) - 1)) == int(lo[i])
            assert (b >> 64) == int(hi[i])
            assert l == int(ln[i])

def test_memory_parity():
    random.seed(34)
    ids = [random.randrange(0, 300) for _ in range(3000)]
    ref = Memory(K=3).observe(ids)
    tm = TensorMemory(K=3).build(ids)
    for k in (1, 2, 3):
        for key, d in random.sample(sorted(ref.tables[k].items()), 60):
            bits, ln = key
            r = tm.lookup(k, np.uint64(bits & ((1 << 64) - 1)), np.uint64(bits >> 64))
            assert r is not None
            got = {int(t): int(c) for t, c in zip(*r)}
            assert got == d
