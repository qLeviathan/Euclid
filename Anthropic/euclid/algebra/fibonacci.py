"""euclid.algebra.fibonacci — the two rails, signed index, integer parity.

Definition 1 (Book II): F2=1, F3=2, F(k+1)=F(k)+F(k-1). We carry the standard
indexing F(0)=0, F(1)=1 so F(2)=1, F(3)=2 as required. Lucas rides alongside
because the kernel distance and the integrity residue read it.

NO FLOAT anywhere in this module. (-1)**n is FORBIDDEN: Python returns a float
for negative n. Use sgn().
"""
NRAIL = 1200          # initial length; the rails grow on demand below

FIB = [0, 1]
LUC = [2, 1]

RAIL_CAP = 8192       # beyond this the rail is not built; fast doubling answers

def _ensure(n: int) -> None:
    while len(FIB) <= n:
        FIB.append(FIB[-1] + FIB[-2])
        LUC.append(LUC[-1] + LUC[-2])

_ensure(NRAIL - 1)


def _fib_pair(n: int):
    """(F(n), F(n+1)) by fast doubling — O(log n) integer multiplications and
    no table. The identities are
        F(2k)   = F(k) * (2 F(k+1) - F(k))
        F(2k+1) = F(k)^2 + F(k+1)^2
    which follow from the matrix power [[1,1],[1,0]]^n. This is what lets the
    shell address of a whole tape word be asked for: F(5,800,000) is one
    number computed in a few dozen multiplications, not a rail of six million
    of them."""
    if n == 0:
        return (0, 1)
    a, b = _fib_pair(n >> 1)
    c = a * ((b << 1) - a)
    d = a * a + b * b
    return (d, c + d) if (n & 1) else (c, d)

def sgn(n: int) -> int:
    """(-1)^n as an integer bit test."""
    return 1 if (n & 1) == 0 else -1

def _fib(n: int) -> int:
    """F(n) for n >= 0: the rail up to RAIL_CAP, fast doubling beyond it."""
    if n < len(FIB):
        return FIB[n]
    if n <= RAIL_CAP:
        _ensure(n)
        return FIB[n]
    return _fib_pair(n)[0]


def F(n: int) -> int:
    if n >= 0:
        return _fib(n)
    m = -n
    return _fib(m) if (m & 1) == 1 else -_fib(m)         # F(-n) = (-1)^(n+1) F(n)


def _luc(n: int) -> int:
    """L(n) = 2 F(n+1) - F(n), so Lucas inherits fast doubling for free."""
    if n < len(LUC):
        return LUC[n]
    if n <= RAIL_CAP:
        _ensure(n)
        return LUC[n]
    a, b = _fib_pair(n)
    return 2 * b - a


def L(n: int) -> int:
    if n >= 0:
        return _luc(n)
    m = -n
    return _luc(m) if (m & 1) == 0 else -_luc(m)         # L(-n) = (-1)^n L(n)

def kernel_den2(D: int) -> int:
    """Squared denominator of the coupling kernel: K(D) = 2/sqrt(L(2D)+2).
    Both parity branches of the sech kernel collapse to this single rail read
    (proved this session: L(D)^2 = 5F(D)^2 = L(2D)+2 on their parity classes).
    Strictly increasing for D>=1, so ranking by K is ranking by |D|."""
    return L(2 * D) + 2
