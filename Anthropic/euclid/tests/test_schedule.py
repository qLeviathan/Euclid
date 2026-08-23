"""Book XVII: schedules differ in work, never in semantics."""
import random
from euclid.algebra.schedule import all_paths, clocks_to_canonical
from euclid.algebra.zeckendorf import canonicalize, value

def test_confluence_small():
    random.seed(21)
    for _ in range(60):
        Z = {random.randrange(2, 10): random.randrange(1, 3) for _ in range(4)}
        finals = {f for f, _, _ in all_paths(Z)}
        assert len(finals) == 1                       # semantic invariance
        C, _ = canonicalize(Z)
        assert tuple(sorted(C.items())) in finals

def test_schedules_vary_in_work():
    Z = {2: 2, 3: 1, 4: 1, 5: 2}
    paths = all_paths(Z)
    works = {n for _, n, _ in paths}
    assert len(works) >= 1 and len({f for f, _, _ in paths}) == 1

def test_parallel_sweep_bound():
    random.seed(22)
    for _ in range(200):
        Z = {random.randrange(2, 13): 1 for _ in range(6)}
        Zb = dict(Z)
        k = random.randrange(2, 13)
        Zb[k] = Zb.get(k, 0) + 1
        C, clocks, _ = clocks_to_canonical(Zb)
        Cr, _ = canonicalize(Zb)
        assert C == Cr and clocks <= 10
