"""euclid.algebra.phi — the exact Z[phi] cost ledger (Book VIII-B).

An element is the integer pair (A, B) meaning E = A*phi + B. Closed under
+, -, x because phi^2 = phi + 1. Powers are Fibonacci pairs EXACTLY:

  phi^n = F(n)*phi + F(n-1)      for every n in Z (negative included).

So "one event at shell k costs phi^k" is bookkept as the integer pair
(F(k), F(k-1)) — no float ever.

ORDERING (exact, integer-only). With phi = (1+sqrt5)/2:
  2E = (A + 2B) + A*sqrt5,  so  sign(E) = sign(u + v*sqrt5),
  u = A + 2B, v = A.
Same signs -> immediate. Opposite signs -> compare u^2 against 5 v^2
(valid because sqrt5 is irrational: u^2 = 5v^2 has no nonzero integer
solution, by descent). This gives a total order compatible with the real
embedding, with NO floating point.

NORM IS NOT ORDER (kept counterexample, Book XXIV discipline):
  N(A*phi + B) = (A*phi+B)(A*psi+B) = B^2 + AB - A^2
is multiplicative and a fine invariant, but INDEFINITE:
  N(2*phi) = -4  while  2*phi > 0.
So the ledger keeps three distinct concepts: the exact pair (value),
the exact comparison (order), and the norm (invariant). Never conflate.

ROLE IN THE LAB: observer sidecar ONLY. The ledger watches commit/routing
paths and prices events; it is not a resolution objective and not a
training objective until Book VIII-C couples it deliberately.
"""
from .fibonacci import F

def sign_uv(u: int, v: int) -> int:
    """Exact sign of u + v*sqrt(5), integers only."""
    if u == 0 and v == 0:
        return 0
    if u >= 0 and v >= 0:
        return 1
    if u <= 0 and v <= 0:
        return -1
    t = u * u - 5 * v * v
    assert t != 0, "u^2 = 5 v^2 impossible for nonzero integers"
    if u > 0:            # v < 0: positive iff u^2 > 5 v^2
        return 1 if t > 0 else -1
    return 1 if t < 0 else -1   # u < 0 < v: positive iff 5 v^2 > u^2

class Zphi:
    """Immutable exact element A*phi + B of Z[phi]."""
    __slots__ = ("A", "B")

    def __init__(self, A: int = 0, B: int = 0):
        assert isinstance(A, int) and isinstance(B, int), "integers only"
        object.__setattr__(self, "A", A)
        object.__setattr__(self, "B", B)

    def __setattr__(self, *a):
        raise AttributeError("Zphi is immutable")

    # ring ----------------------------------------------------------------
    def __add__(self, o):  return Zphi(self.A + o.A, self.B + o.B)
    def __sub__(self, o):  return Zphi(self.A - o.A, self.B - o.B)
    def __neg__(self):     return Zphi(-self.A, -self.B)
    def __mul__(self, o):
        if isinstance(o, int):
            return Zphi(self.A * o, self.B * o)
        # (A phi + B)(C phi + D) = (AC + AD + BC) phi + (AC + BD)
        A, B, C, D = self.A, self.B, o.A, o.B
        return Zphi(A * C + A * D + B * C, A * C + B * D)
    __rmul__ = __mul__

    def __eq__(self, o):   return self.A == o.A and self.B == o.B
    def __hash__(self):    return hash((self.A, self.B))
    def __repr__(self):    return f"Zphi({self.A}φ+{self.B})"

    # order ---------------------------------------------------------------
    def sign(self) -> int:
        return sign_uv(self.A + 2 * self.B, self.A)

    def cmp(self, o) -> int:
        return (self - o).sign()

    def __lt__(self, o):   return self.cmp(o) < 0
    def __le__(self, o):   return self.cmp(o) <= 0
    def __gt__(self, o):   return self.cmp(o) > 0

    # invariant -----------------------------------------------------------
    def norm(self) -> int:
        """Multiplicative field norm. INDEFINITE — never an energy order."""
        return self.B * self.B + self.A * self.B - self.A * self.A

    def pair(self):
        return (self.A, self.B)

ZERO = Zphi(0, 0)
ONE = Zphi(0, 1)
PHI = Zphi(1, 0)

def phi_pow(n: int) -> Zphi:
    """phi^n = F(n) phi + F(n-1), exact for all integer n."""
    return Zphi(F(n), F(n - 1))

def event_cost(shell: int) -> Zphi:
    """Price of one physical event at shell k: phi^k as an exact pair."""
    return phi_pow(shell)

class PhiLedger:
    """Observer sidecar: accumulates exact event costs; never decides."""
    __slots__ = ("total", "events")

    def __init__(self):
        self.total = ZERO
        self.events = 0

    def charge(self, shell: int, times: int = 1):
        self.total = self.total + event_cost(shell) * times
        self.events += times
        return self

    def pair(self):
        return self.total.pair()
