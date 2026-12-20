"""The (n, m) ladder: ordering law, causality, pool correctness, resolution."""
from caslo_lm.memory.backoff_ladder import BackoffLadderMemory, sigma

def test_sigma_matches_definition():
    F = [0, 1]
    while F[-1] < 10 ** 9:
        F.append(F[-1] + F[-2])
    for v in list(range(1, 5000)) + [10 ** 6, 10 ** 9 - 7]:
        k = sigma(v)
        assert F[k] <= v < F[k + 1]

def test_ordering_law_mixed_before_exact_floor():
    m = BackoffLadderMemory(max_order=8, exact_floor=3, mixed=True)
    kinds = [k[:2] for k in m._keys(list(range(20)))]
    # every M(e, ·) must appear before E(e)
    for e in (1, 2, 3):
        pos_M = [i for i, k in enumerate(kinds) if k == ("M", e)]
        pos_E = kinds.index(("E", e))
        assert pos_M and all(p < pos_E for p in pos_M)

def test_causal_online_and_resolution():
    m = BackoffLadderMemory(max_order=4, vocab=256)
    seq = [5, 9, 5, 9, 5, 9, 5]
    for i in range(len(seq)):
        s = m.serve(seq[:i])
        m.observe_step(seq[:i], seq[i])
    s = m.serve(seq)                     # history ...9,5 -> expect 9
    assert s.candidates[0][0] == 9
    # resolution: count first, then smallest symbol
    m2 = BackoffLadderMemory(max_order=2)
    m2.observe([1, 7, 1, 7, 1, 3])
    top = m2.serve([1]).candidates
    assert top[0][0] == 7 and top[0][1] == 2

def test_mixed_arm_actually_fires_on_pooled_repeat():
    """Two contexts share pools but differ exactly; the mixed arm serves
    where exact fails and reports itself."""
    m = BackoffLadderMemory(max_order=4, exact_floor=1, mixed=True)
    a = [100, 40, 12, 7]                  # observed once, next = 55
    m.observe_step(a, 55)
    # the query shares only the final symbol exactly; every older slot
    # differs as a symbol but agrees as a pool — so E4..E2 are empty and
    # the mixed arm is the finest key with support
    from caslo_lm.memory.backoff_ladder import sigma as sg
    q = [101, 41, 13, 7]
    for qa_, aa in zip(q[:3], a[:3]):
        assert qa_ != aa and sg(qa_ + 1) == sg(aa + 1)
    s = m.serve(q)
    assert s.arm.startswith("M("), s.arm
    assert s.candidates[0][0] == 55
