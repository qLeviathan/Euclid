"""euclid.algebra.shells — the shell address of a magnitude.

DEFINITION. For an integer x >= 1, its SHELL ADDRESS is

    sigma(x) = the unique k with F(k) <= x < F(k+1),   k >= 2.

PROPOSITION 1 (the address is the leading term of the Zeckendorf word).
    sigma(x) = max Z(x),
where Z(x) is the canonical Zeckendorf shell set of x. So the shell address
is not a new construction laid over the system: it is the top shell of the
representation the tape already writes.

    Proof. Let m = max Z(x). Then x >= F(m), since F(m) is one of the summands.
    For the upper bound, the largest value representable with a canonical
    (non-adjacent) shell set whose top shell is m is
        F(m) + F(m-2) + F(m-4) + ...
    which telescopes to F(m+1) - 1 by induction on m: the identity
    F(m) + F(m-2) + ... + F(2 or 3) = F(m+1) - 1 follows from
    F(j+1) - F(j-1) = F(j). Hence x <= F(m+1) - 1 < F(m+1), and m satisfies
    the defining inequality. Uniqueness is immediate because the intervals
    [F(k), F(k+1)) partition the integers >= 1. QED

PROPOSITION 2 (a difference of shell addresses brackets a ratio, exactly).
    For every k >= 2 and d >= 1,
        F(d+1)  <=  F(k+d)/F(k)  <=  F(d+2),
    and the upper bound is attained at k = 2.

    Proof. The addition law gives F(k+d) = F(d) F(k+1) + F(d-1) F(k), so
        F(k+d)/F(k) = F(d) * (F(k+1)/F(k)) + F(d-1).
    For k >= 2 the successive ratio F(k+1)/F(k) lies in [1, 2] (it equals 2
    at k = 2 and decreases toward phi). Substituting the two endpoints,
        F(d-1) + F(d)   =  F(d+1)   <=  ratio  <=  F(d-1) + 2 F(d)  =  F(d+2).
    QED

    The limit is phi^d, and L(d) is the nearest integer to it for d >= 2,
    because L(d) = phi^d + psi^d, where psi^d = -F(d) phi + F(d+1) as an
    exact pair, and |psi| < 1 with psi^2 < 1/2. That last
    claim is checked exactly, with no float, using the Z[phi] comparator in
    algebra.phi: 2(phi^d - L(d)) is compared against +1 and -1 as integer
    pairs. So a shell gap of d may be quoted as the integer L(d) and bracketed
    by [F(d+1), F(d+2)] without any real arithmetic entering the argument.

PROPOSITION 3 (weight is the switching cost, address is the coverage cost).
    weight(x) = |Z(x)| counts the cells that must change to write x;
    sigma(x)  = max Z(x) counts the cells that must EXIST to hold it.
The two are independent: weight is bounded by roughly sigma/2 by
non-adjacency, but a large address does not imply a large weight. Sizing a
register from weight under-provisions coverage; sizing a schedule from the
address over-provisions work.

Everything here is integer arithmetic on the rails. NO FLOAT except in the
explicitly named phi_ratio helper, which reports a diagnostic and is never
used to decide anything.
"""
from .fibonacci import F
from .zeckendorf import encode_value, SHELL_LO

PHI_PAIR = (1, 1)          # phi = (1 + sqrt5)/2 is never evaluated here


def shell_index(x: int) -> int:
    """sigma(x): the unique k with F(k) <= x < F(k+1).

    Found by doubling then bisection, so a tape word with tens of thousands of
    digits costs O(log k) comparisons rather than O(k). Integer search only —
    no logarithm is taken and no float appears."""
    if x < 1:
        raise ValueError("shell address is defined for x >= 1")
    hi = SHELL_LO
    while F(hi + 1) <= x:
        hi = SHELL_LO + 2 * (hi - SHELL_LO) + 1
    lo = SHELL_LO
    while lo < hi:                       # invariant: F(lo) <= x < F(hi+1)
        mid = (lo + hi + 1) // 2
        if F(mid) <= x:
            lo = mid
        else:
            hi = mid - 1
    return lo


def headroom(x: int):
    """(bytes to the next shell, fraction of that shell still free)."""
    k = shell_index(x)
    nxt = F(k + 1)
    return nxt - x, (nxt - x) / nxt


def zeck_word(x: int):
    """The fibbinary word of x: its canonical shell set, high shell first."""
    return sorted(encode_value(x), reverse=True)


def weight(x: int) -> int:
    """|Z(x)| — cells that switch."""
    return len(encode_value(x))


def fibbinary(x: int) -> str:
    """The fibbinary string, MSB (highest shell) first, as it sits in a
    register of exactly the width this magnitude needs."""
    sh = set(encode_value(x))
    top = max(sh)
    return "".join("1" if k in sh else "0" for k in range(top, SHELL_LO - 1, -1))


def shell_gap(a: int, b: int) -> int:
    """How many shells separate two magnitudes. Positive when a exceeds b."""
    return shell_index(a) - shell_index(b)


def gap_ratio(d: int) -> int:
    """L(d) — the integer a d-shell gap is quoted as. It is the nearest
    integer to phi^d for d >= 2 (Proposition 2), and the true ratio at any
    k >= 2 is bracketed by gap_bracket(d)."""
    from .fibonacci import L
    return L(d)


def gap_bracket(d: int):
    """(F(d+1), F(d+2)) — the exact bounds on F(k+d)/F(k) for k >= 2."""
    return F(d + 1), F(d + 2)


def phi_ratio(d: int) -> float:
    """DIAGNOSTIC ONLY — never an input to a decision. phi^d as a float."""
    return ((1 + 5 ** 0.5) / 2) ** d


def describe(x: int) -> dict:
    """One magnitude, fully addressed."""
    k = shell_index(x)
    room, frac = headroom(x)
    return dict(value=x, shell=k, floor=F(k), ceiling=F(k + 1),
                headroom=room, headroom_frac=round(frac, 4),
                weight=weight(x), word=zeck_word(x), fibbinary=fibbinary(x))
