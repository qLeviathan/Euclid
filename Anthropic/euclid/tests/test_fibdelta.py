"""The delta-from-max-F code: bijection, pool law, agreement with the tape."""
import random
from euclid.algebra.fibonacci import F
from euclid.algebra.fibdelta import encode, decode, pool, pool_id, pool_sizes
from euclid.algebra.zeckendorf import encode_value

def test_bijection_exhaustive_then_sampled():
    for v in range(1, 60000):
        k0, gaps = encode(v)
        assert decode(k0, gaps) == v
        assert all(d >= 2 for d in gaps)
    rng = random.Random(31)
    for _ in range(4000):
        v = rng.randint(1, 10 ** 14)
        k0, gaps = encode(v)
        assert decode(k0, gaps) == v

def test_same_partition_as_the_tape():
    """The code walks the SAME shells greedy Zeckendorf lights — reversed."""
    for v in range(1, 30000):
        k0, gaps = encode(v)
        shells = [k0]
        for d in gaps:
            shells.append(shells[-1] - d)
        assert sorted(shells) == encode_value(v)

def test_pools_partition_at_every_depth():
    vals = list(range(1, 20000))
    for depth in (0, 1, 2, 3, 4):
        boxes = pool_sizes(vals, depth)
        assert sum(boxes.values()) == len(vals)
        # deeper never coarser
        if depth:
            finer = pool_sizes(vals, depth + 1)
            assert len(finer) >= len(boxes)

def test_prefix_law():
    """Sharing a depth-p pool == sharing top shells and a small remainder."""
    rng = random.Random(7)
    for _ in range(2000):
        v = rng.randint(2, 10 ** 9)
        k0, gaps = encode(v)
        # a value built by altering only detail BELOW the prefix stays pooled
        p = min(2, 1 + len(gaps))
        anchor = pool(v, p)
        # rebuild the prefix value, then add a different legal tail
        base = decode(anchor[0], anchor[1:]) if p else 0
        k_last = anchor[0] - sum(anchor[1:])
        for tail_gap in (2, 3, 4):
            if k_last - tail_gap >= 2:
                w = base + F(k_last - tail_gap)
                assert pool(w, p) == anchor
                if encode(w)[1][:p - 1] != anchor[1:]:
                    raise AssertionError("prefix altered by tail")

def test_pool_id_injective_over_prefixes():
    seen = {}
    for v in range(1, 120000):
        for depth in (1, 2, 3):
            pid = pool_id(v, depth)
            pv = pool(v, depth)
            if pid in seen:
                assert seen[pid] == pv
            seen[pid] = pv

def test_gpt2_vocab_pool_statistics():
    """The coarsening the ladder will lean on, measured over the id space."""
    vals = [t + 1 for t in range(50257)]
    d1 = pool_sizes(vals, 1)
    d2 = pool_sizes(vals, 2)
    d3 = pool_sizes(vals, 3)
    assert len(d1) == 23                      # top shells 2..24
    # a full interior box holds the whole interval [F(k), F(k+1)):
    assert max(d1.values()) == F(24) - F(23) == 17711
    assert d1[(23,)] == F(24) - F(23)
    # the top box is truncated by the vocabulary itself:
    assert d1[(24,)] == 50257 - F(24) + 1 == 3890
    assert len(d2) > len(d1) and len(d3) > len(d2)
    # median pool size collapses fast with depth — the dial the ladder turns
    import statistics
    assert statistics.median(d3.values()) < statistics.median(d2.values())            < statistics.median(d1.values())
