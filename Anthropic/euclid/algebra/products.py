"""euclid.algebra.products — the long-range product identities (Book VIII-C prep).

THE FOUR PRODUCT LAWS (verified exhaustively in tests/test_products.py over
m, n in [-30, 60]^2, negative indices included via the signed rails):

  P1   F(m)·L(n) = F(m+n) + (-1)^n F(m-n)        object x context
  P2   L(m)·F(n) = F(m+n) - (-1)^n F(m-n)        context x object
  P3   L(m)·L(n) = L(m+n) + (-1)^n L(m-n)        context x context
  P4   5F(m)·F(n) = L(m+n) - (-1)^n L(m-n)       object x object (5-scaled)

Every product decomposes into exactly TWO addresses — the sum index m+n and
the difference index m-n — plus a parity orientation (-1)^n. This is the
routing primitive: an interaction between coordinates m and n yields an
outward (composed) coordinate and a relative (return) coordinate without
visiting anything between them.

INTERPRETATION (hypothesis under test, not a settled claim): F-addresses
name instances/objects, L-addresses name contexts/roles; m+n is the outward
context jump, m-n the relative re-entry, parity the orientation sheet.
The sinh/cosh reading (phi^n = e^{n ln phi}; (F_n, L_n) an exact integer
sampling of the two hyperbolic directions) is EXPLANATORY ONLY — runtime
arithmetic stays in Z: rails, index sums, Zeckendorf. NO FLOAT.

Gap routing: a context displacement Delta decomposes as zeck_hops(Delta) —
the Zeckendorf shell set of Delta — so a span of length Delta is crossed in
|zeck(Delta)| hops, each an integer index move. Route replay identity:
sum of F(hop shells) == Delta exactly, non-adjacency preserved.
"""
from .fibonacci import F, L, sgn
from .zeckendorf import encode_value

# ---------------------------------------------------------------- products
def fl_product(m: int, n: int):
    """P1 as structure: F(m)L(n) -> [('F', m+n, +1), ('F', m-n, (-1)^n)]."""
    return [("F", m + n, 1), ("F", m - n, sgn(n))]

def lf_product(m: int, n: int):
    """P2: L(m)F(n) -> sum rail minus oriented difference rail."""
    return [("F", m + n, 1), ("F", m - n, -sgn(n))]

def ll_product(m: int, n: int):
    """P3: L(m)L(n) on the L rail."""
    return [("L", m + n, 1), ("L", m - n, sgn(n))]

def ff_product(m: int, n: int):
    """P4: 5 F(m)F(n) on the L rail (note the 5-scaling on the left side)."""
    return [("L", m + n, 1), ("L", m - n, -sgn(n))]

def terms_value(terms) -> int:
    """Evaluate a term list exactly on the integer rails."""
    tot = 0
    for rail, idx, s in terms:
        tot += s * (F(idx) if rail == "F" else L(idx))
    return tot

# ---------------------------------------------------------------- routing
def zeck_hops(delta: int):
    """Gap -> hop shells: the Zeckendorf decomposition of Delta, descending.
    |hops| <= log_phi(Delta) + O(1); each hop is one index move."""
    if delta <= 0:
        raise ValueError("gap must be positive")
    return sorted(encode_value(delta), reverse=True)

def route(delta: int):
    """Compile a gap into a verified route.

    Returns dict(hops=[shells], depth=len, replay=Delta reconstructed,
    ok=exact replay identity, parities=[(-1)^k per hop]).
    The route IS the batch composition (k_A,q_A)*(k_B,q_B)=(k_A+k_B, ...)
    specialised to pure index displacement: hop composition is index
    addition, and the replay check is the composed displacement."""
    hops = zeck_hops(delta)
    replay = 0
    for k in hops:
        replay += F(k)
    return dict(hops=hops, depth=len(hops), replay=replay,
                ok=(replay == delta), parities=[sgn(k) for k in hops])

def fl_route(m: int, n: int):
    """One FL interaction as a routing tuple: (sum index, |diff|, parity).
    The exact identity P1 backs it; parity orients the difference rail."""
    return dict(sum_index=m + n, diff_index=abs(m - n), parity=sgn(n),
                exact=F(m) * L(n) == terms_value(fl_product(m, n)))
