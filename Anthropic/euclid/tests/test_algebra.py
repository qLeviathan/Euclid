import random, itertools, pytest
from euclid.algebra.fibonacci import F, L, sgn, kernel_den2
from euclid.algebra.zeckendorf import (value, encode_value, canonicalize,
    validate, mask_of, shells_of, compose_masks, SHELL_LO)

def test_rails():
    for k in range(-60, 200):
        assert F(k) == F(k-1) + F(k-2)
        assert L(k) == L(k-1) + L(k-2)
    for n in range(0, 80):
        assert L(n)*L(n) - 5*F(n)*F(n) == 4*sgn(n)

def test_kernel_collapse_and_monotone():
    for D in range(1, 200):
        lhs = L(D)*L(D) if D % 2 == 0 else 5*F(D)*F(D)
        assert lhs == kernel_den2(D)
        assert kernel_den2(D) < kernel_den2(D+1)

def test_prop1_value_preservation():
    random.seed(2)
    for _ in range(400):
        Z = {}
        for _ in range(random.randrange(1, 9)):
            k = random.randrange(SHELL_LO, 30)
            Z[k] = Z.get(k, 0) + random.randrange(1, 3)
        v = value(Z)
        C, _ = canonicalize(Z)
        assert value(C) == v
        assert validate(C)

def test_prop2_idempotence():
    random.seed(3)
    for _ in range(200):
        Z = {random.randrange(SHELL_LO, 25): random.randrange(1, 3) for _ in range(5)}
        C1, _ = canonicalize(Z)
        C2, _ = canonicalize(C1)
        assert C1 == C2

def test_prop3_uniqueness_oracle_parity():
    """canonicalize agrees with the greedy oracle for every value: uniqueness."""
    for n in range(1, 4000):
        Z = {}
        m = n
        # decompose n arbitrarily into shell multiset (worst case: all shell 2)
        Z[SHELL_LO] = m
        C, _ = canonicalize(Z)
        assert sorted(C) == encode_value(n)
    random.seed(4)
    for _ in range(300):
        a, b = random.randrange(1, 10**6), random.randrange(1, 10**6)
        m, _ = compose_masks(mask_of(encode_value(a)), mask_of(encode_value(b)))
        assert shells_of(m) == encode_value(a + b)

def test_trace_shape():
    _, ev = canonicalize({2: 5, 3: 2, 7: 1}, trace=True)
    assert ev and all({"rule","site","changed","span","occupancy"} <= set(e) for e in ev)
