import random
from euclid.algebra.fold import fold_ordered, unfold_ordered, fibcode, append_token, tape_set_bits

def test_roundtrip_random():
    random.seed(11)
    for _ in range(1500):
        seq = [random.randrange(0, 50257) for _ in range(random.randrange(1, 60))]
        b, l = fold_ordered(seq)
        assert unfold_ordered(b, l) == seq

def test_injectivity_exhaustive_vocab4():
    seen = {}
    n = 0
    for L in range(1, 6):
        for seq in __import__("itertools").product(range(4), repeat=L):
            n += 1
            w = fold_ordered(list(seq))
            assert w not in seen or seen[w] == seq
            seen[w] = seq
    assert n == 1364 and len(seen) == 1364     # zero collisions, Book IV

def test_append_matches_fold():
    random.seed(12)
    seq = [random.randrange(0, 50257) for _ in range(200)]
    b = 0; l = 0
    for t in seq:
        b, l = append_token(b, l, t)
    assert (b, l) == fold_ordered(seq)

def test_tape_cost_is_weight_plus_one():
    from euclid.algebra.zeckendorf import encode_value
    for t in [0, 1, 7, 509, 50000]:
        assert tape_set_bits(t) == len(encode_value(t + 1)) + 1
