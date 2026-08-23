"""Book IV executed: which coordinates distinguish order, measured."""
import itertools, random
from euclid.algebra.zeckendorf import canonicalize, value, mask_of, encode_value, compose_masks
from euclid.algebra.fold import fold_ordered
from euclid.algebra.state import State

def images(keyfn, seqs):
    seen = {}
    coll = 0
    for s in seqs:
        k = keyfn(s)
        if k in seen and seen[k] != s:
            coll += 1
        seen[k] = s
    return len(seen), coll

def test_value_collides_fold_does_not():
    seqs = [tuple(p) for p in itertools.product(range(1, 5), repeat=3)]
    def by_sum(s):
        return sum(s)
    def by_or(s):
        m = 0
        for t in s:
            m, _ = compose_masks(m, mask_of(encode_value(t + 1)))
        return m
    def by_fold(s):
        return fold_ordered(list(s))
    n = len(seqs)
    u_sum, c_sum = images(by_sum, seqs)
    u_or,  c_or  = images(by_or,  seqs)
    u_f,   c_f   = images(by_fold, seqs)
    assert c_f == 0 and u_f == n            # fold: injective
    assert u_sum < n and u_or < n            # value/OR: order-blind (collide)

def test_named_permutations_distinguished():
    A, B, C = 17, 4, 29
    S = {}
    for perm in [(A,B,C), (A,C,B), (B,A,C)]:
        st = State()
        for t in perm:
            st.commit(t)
        S[perm] = st.address()
    assert len(set(S.values())) == 3

def test_repeated_symbols():
    random.seed(9)
    seqs = set()
    while len(seqs) < 500:
        seqs.add(tuple(random.choice([2, 2, 2, 5, 9]) for _ in range(6)))
    _, coll = images(lambda s: fold_ordered(list(s)), list(seqs))
    assert coll == 0
