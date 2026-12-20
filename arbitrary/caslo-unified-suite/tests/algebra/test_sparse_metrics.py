import random
from caslo_live.canonicalizer import Canonicalizer
from caslo_live.zeckendorf import encode
from caslo_lm.algebra.sparse_metrics import SparseMetricsCanonicalizer


def test_sparse_metrics_matches_trace_engine():
    rng = random.Random(20260823)
    full = Canonicalizer(512)
    fast = SparseMetricsCanonicalizer(512)
    for _ in range(250):
        token = rng.randrange(0, 258)
        positions = [24 + i for i, b in enumerate(encode(token + 1)) if b]
        a = full.inject_positions(positions) if len(positions) > 1 else full.inject(positions[0], 1)
        b = fast.inject_positions(positions) if len(positions) > 1 else fast.inject(positions[0], 1)
        assert a.state == b.state
        assert a.cycles == b.cycles
        assert a.rules == b.rules
        assert len(a.touched) == b.touched
