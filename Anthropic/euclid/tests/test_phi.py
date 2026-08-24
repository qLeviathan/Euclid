"""Book VIII-B: the exact Z[phi] ledger — ring, order, powers, norm-is-not-order."""
import random
from euclid.algebra.fibonacci import F, sgn
from euclid.algebra.phi import Zphi, phi_pow, sign_uv, PHI, ONE, ZERO, PhiLedger

def test_ring_laws():
    rng = random.Random(5)
    for _ in range(500):
        x = Zphi(rng.randint(-99, 99), rng.randint(-99, 99))
        y = Zphi(rng.randint(-99, 99), rng.randint(-99, 99))
        z = Zphi(rng.randint(-99, 99), rng.randint(-99, 99))
        assert (x + y) + z == x + (y + z)
        assert x * (y + z) == x * y + x * z
        assert x * y == y * x
        assert (x * y) * z == x * (y * z)
    assert PHI * PHI == PHI + ONE          # phi^2 = phi + 1

def test_phi_pow_additivity():
    for m in range(-15, 31):
        for n in range(-15, 31):
            assert phi_pow(m) * phi_pow(n) == phi_pow(m + n)
    assert phi_pow(0) == ONE
    assert phi_pow(1) == PHI
    for n in range(-30, 61):
        assert phi_pow(n) == Zphi(F(n), F(n - 1))

def test_order_trichotomy_transitivity():
    rng = random.Random(8)
    xs = [Zphi(rng.randint(-50, 50), rng.randint(-50, 50)) for _ in range(60)]
    for x in xs:
        for y in xs:
            c = x.cmp(y)
            assert c in (-1, 0, 1)
            assert c == -y.cmp(x)          # antisymmetry
            if c == 0:
                assert x == y              # sqrt5 irrational: 0 only at equality
    for x in xs[:25]:
        for y in xs[:25]:
            for z in xs[:25]:
                if x.cmp(y) <= 0 and y.cmp(z) <= 0:
                    assert x.cmp(z) <= 0   # transitivity

def test_order_adversarial_psi_powers():
    """F(n+1) - F(n) phi = psi^n, whose sign is (-1)^n and magnitude
    shrinks like phi^-n: the hardest exact comparisons the ledger faces."""
    for n in range(0, 300):
        assert Zphi(-F(n), F(n + 1)).sign() == sgn(n)

def test_order_vs_scaled_rationals():
    # compare phi against p/q by comparing q*phi vs p exactly
    known = [(3, 2, 1), (8, 5, 1), (13, 8, -1), (1597, 987, -1), (987, 610, 1)]
    for p, q, s in known:   # sign of (q*phi - p) = -sign(p/q - phi)
        assert (Zphi(q, 0) - Zphi(0, p)).sign() == s

def test_norm_multiplicative_and_not_order():
    rng = random.Random(13)
    for _ in range(400):
        x = Zphi(rng.randint(-40, 40), rng.randint(-40, 40))
        y = Zphi(rng.randint(-40, 40), rng.randint(-40, 40))
        assert (x * y).norm() == x.norm() * y.norm()
    # THE KEPT COUNTEREXAMPLE: 2phi is positive, its norm is negative.
    twophi = Zphi(2, 0)
    assert twophi.sign() == 1
    assert twophi.norm() == -4
    # therefore norm ordering would misrank a positive energy below zero.

def test_sign_uv_edge():
    assert sign_uv(0, 0) == 0
    assert sign_uv(1, 0) == 1 and sign_uv(-1, 0) == -1
    assert sign_uv(0, 1) == 1 and sign_uv(0, -1) == -1
    assert sign_uv(-2, 1) == 1     # sqrt5 > 2
    assert sign_uv(3, -1) == 1     # 3 > sqrt5
    assert sign_uv(2, -1) == -1    # 2 < sqrt5
    assert sign_uv(-3, 1) == -1

def test_ledger_observer():
    led = PhiLedger().charge(5).charge(5).charge(7, 3)
    # 2 phi^5 + 3 phi^7 = 2(5phi+3) + 3(13phi+8) = 49 phi + 30
    assert led.pair() == (49, 30)
    assert led.events == 5
