"""Book VIII prep: the product identities, exhaustively, negative indices included."""
from euclid.algebra.fibonacci import F, L, sgn
from euclid.algebra.products import (fl_product, lf_product, ll_product,
                                     ff_product, terms_value, zeck_hops,
                                     route, fl_route)

RNG_M = range(-30, 61)
RNG_N = range(-30, 61)

def test_p1_fl():
    for m in RNG_M:
        for n in RNG_N:
            assert F(m) * L(n) == terms_value(fl_product(m, n))

def test_p2_lf():
    for m in RNG_M:
        for n in RNG_N:
            assert L(m) * F(n) == terms_value(lf_product(m, n))

def test_p3_ll():
    for m in RNG_M:
        for n in RNG_N:
            assert L(m) * L(n) == terms_value(ll_product(m, n))

def test_p4_ff():
    for m in RNG_M:
        for n in RNG_N:
            assert 5 * F(m) * F(n) == terms_value(ff_product(m, n))

def test_classical_companions():
    for m in range(-20, 41):
        for n in range(-20, 41):
            assert F(m + n) == F(m) * F(n + 1) + F(m - 1) * F(n)
            assert 2 * F(m + n) == F(m) * L(n) + L(m) * F(n)
    for n in range(-30, 61):
        assert F(2 * n) == F(n) * L(n)
        assert L(n) * L(n) - 5 * F(n) * F(n) == 4 * sgn(n)

def test_zeck_hops_replay():
    for delta in list(range(1, 2000)) + [4181, 46368, 832040, 1346269, 10 ** 6]:
        r = route(delta)
        assert r["ok"] and r["replay"] == delta
        hops = r["hops"]
        assert all(hops[i] - hops[i + 1] >= 2 for i in range(len(hops) - 1)), \
            "adjacent shells in a route"

def test_route_depth_log():
    # depth is |zeck| <= index of the largest Fibonacci <= delta ~ log_phi
    for e in range(8, 21):
        d = route(2 ** e)["depth"]
        assert d <= e + 2   # log_phi(2^e) = e * 1.44..., zeck terms far fewer

def test_fl_route_exact():
    for m in range(2, 40):
        for n in range(1, 20):
            assert fl_route(m, n)["exact"]
