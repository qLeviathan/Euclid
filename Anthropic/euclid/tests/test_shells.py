"""The shell address, proved against the encoder the tape already uses."""
import random
from euclid.algebra.fibonacci import F, L
from euclid.algebra.zeckendorf import encode_value, value, validate, SHELL_LO
from euclid.algebra.shells import (shell_index, headroom, zeck_word, weight,
                                   fibbinary, shell_gap, gap_ratio, describe)

def test_prop1_address_is_top_zeckendorf_shell():
    """sigma(x) = max Z(x), exhaustively small and sampled large."""
    for x in range(1, 20000):
        assert shell_index(x) == max(encode_value(x))
    rng = random.Random(21)
    for _ in range(4000):
        x = rng.randint(1, 10 ** 12)
        assert shell_index(x) == max(encode_value(x))

def test_prop1_interval_is_exact():
    for x in range(1, 30000):
        k = shell_index(x)
        assert F(k) <= x < F(k + 1)

def test_telescoping_upper_bound():
    """The densest canonical word topped at m sums to F(m+1) - 1."""
    for m in range(2, 60):
        shells = list(range(m, SHELL_LO - 1, -2))
        assert all(shells[i] - shells[i + 1] == 2 for i in range(len(shells) - 1))
        assert sum(F(k) for k in shells) == F(m + 1) - 1

def test_encoder_roundtrip_and_canonicity():
    rng = random.Random(4)
    for _ in range(3000):
        x = rng.randint(1, 10 ** 14)
        sh = encode_value(x)
        assert value({k: 1 for k in sh}) == x
        assert validate({k: 1 for k in sh})
        assert all(sh[i + 1] - sh[i] >= 2 for i in range(len(sh) - 1))

def test_prop2_bracket_is_exact_and_integer():
    """F(d+1) <= F(k+d)/F(k) <= F(d+2) for k >= 2, upper attained at k = 2.
    Stated as integers so no float enters the argument."""
    from euclid.algebra.shells import gap_bracket
    for d in range(1, 14):
        lo, hi = gap_bracket(d)
        for k in range(2, 70):
            assert lo * F(k) <= F(k + d) <= hi * F(k), (d, k)
        assert F(2 + d) == hi * F(2)                     # tight at k = 2
    assert gap_ratio(7) == L(7) == 29

def test_prop2_lucas_is_the_nearest_integer_to_phi_power():
    """|phi^d - L(d)| < 1/2 for d >= 2, proved with the exact Z[phi] order:
    compare 2(phi^d - L(d)) against +1 and -1 as integer pairs."""
    from euclid.algebra.phi import Zphi, phi_pow
    for d in range(2, 80):
        diff = (phi_pow(d) - Zphi(0, L(d))) * 2
        assert diff.cmp(Zphi(0, 1)) < 0
        assert diff.cmp(Zphi(0, -1)) > 0
    # the defining identity, exactly: phi^d + psi^d = L(d), where the
    # conjugate power is psi^d = -F(d) phi + F(d+1)
    for d in range(0, 60):
        assert phi_pow(d) + Zphi(-F(d), F(d + 1)) == Zphi(0, L(d))

def test_prop3_weight_vs_address_are_independent():
    """Non-adjacency caps weight at ceil((sigma-1)/2); a large address does
    not force a large weight — F(40) alone has weight 1."""
    for x in range(1, 40000):
        k = shell_index(x)
        assert weight(x) <= (k - SHELL_LO) // 2 + 1
    assert weight(F(40)) == 1 and shell_index(F(40)) == 40

def test_fibbinary_string_has_no_adjacent_ones():
    rng = random.Random(9)
    for _ in range(2000):
        x = rng.randint(1, 10 ** 10)
        s = fibbinary(x)
        assert "11" not in s
        assert s[0] == "1"
        assert sum(F(shell_index(x) - i) for i, c in enumerate(s) if c == "1") == x

def test_carry_and_split_move_the_address_predictably():
    """R1 raises the address by at most one shell; R3 never lowers the mass."""
    from euclid.structure.fabric import settle
    for k in range(4, 40):
        r = settle([k, k + 1])
        assert r["shells"] == [k + 2] and r["carries"] == 1
        assert shell_index(r["f_value"]) == k + 2
        d = settle([k, k])
        assert d["shells"] == [k - 2, k + 1] and d["splits"] == 1
        assert d["f_value"] == 2 * F(k)
        assert shell_index(d["f_value"]) == shell_index(2 * F(k))

def test_describe_is_self_consistent():
    for x in (1, 2, 3, 50257, 9_939_175_715, 209_715_200):
        d = describe(x)
        assert d["floor"] <= x < d["ceiling"]
        assert sum(F(k) for k in d["word"]) == x
        assert d["weight"] == len(d["word"])
        assert d["headroom"] == d["ceiling"] - x
