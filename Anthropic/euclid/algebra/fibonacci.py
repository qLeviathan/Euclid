"""euclid.algebra.fibonacci — the two rails, signed index, integer parity.

Definition 1 (Book II): F2=1, F3=2, F(k+1)=F(k)+F(k-1). We carry the standard
indexing F(0)=0, F(1)=1 so F(2)=1, F(3)=2 as required. Lucas rides alongside
because the kernel distance and the integrity residue read it.

NO FLOAT anywhere in this module. (-1)**n is FORBIDDEN: Python returns a float
for negative n. Use sgn().
"""
NRAIL = 1200          # long enough for tape-level values in the experiments

FIB = [0, 1]
LUC = [2, 1]
while len(FIB) < NRAIL:
    FIB.append(FIB[-1] + FIB[-2])
    LUC.append(LUC[-1] + LUC[-2])

def sgn(n: int) -> int:
    """(-1)^n as an integer bit test."""
    return 1 if (n & 1) == 0 else -1

def F(n: int) -> int:
    if n >= 0:
        return FIB[n]
    return FIB[-n] if ((-n) & 1) == 1 else -FIB[-n]      # F(-n) = (-1)^(n+1) F(n)

def L(n: int) -> int:
    if n >= 0:
        return LUC[n]
    return LUC[-n] if ((-n) & 1) == 0 else -LUC[-n]      # L(-n) = (-1)^n L(n)

def kernel_den2(D: int) -> int:
    """Squared denominator of the coupling kernel: K(D) = 2/sqrt(L(2D)+2).
    Both parity branches of the sech kernel collapse to this single rail read
    (proved this session: L(D)^2 = 5F(D)^2 = L(2D)+2 on their parity classes).
    Strictly increasing for D>=1, so ranking by K is ranking by |D|."""
    return L(2 * D) + 2
