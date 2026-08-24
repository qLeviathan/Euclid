# zeck_primes_whirl.py -- integer-only, no floats in any check.
# NOMENCLATURE: n ranges over non-negative integers. F_1=F_2=1, F_k=F_{k-1}+F_{k-2}.
# L_0=2, L_1=1, L_k=L_{k-1}+L_{k-2}. A word is the set of tooth indices k>=2 of a
# Zeckendorf representation, no two adjacent. gap = difference of neighbouring tooth
# indices. A comb run = maximal block of teeth with every gap exactly 2.
# circ(a,b) = Knuth product: sum of F_{i+j} over teeth i of a, j of b.
# down(n) = every tooth shifted one index down (F_2 -> F_1 = 1).
import sys, math
from collections import Counter
N = int(sys.argv[1]) if len(sys.argv) > 1 else 40000
F = [0, 1]
while len(F) < 400: F.append(F[-1] + F[-2])
L = [2, 1]
while len(L) < 400: L.append(L[-1] + L[-2])

def zeck(n):
    idx = []; k = len(F) - 1
    while n > 0:
        while F[k] > n: k -= 1
        idx.append(k); n -= F[k]; k -= 2
    return idx
def val(idx):  return sum(F[k] for k in idx)
def down(n):   return sum(F[k - 1] for k in zeck(n))
def circ(a, b): return sum(F[i + j] for i in zeck(a) for j in zeck(b))
def gaps(idx): return [idx[i] - idx[i + 1] for i in range(len(idx) - 1)]
def runs(idx):
    out = []; top = idx[0]; t = 1
    for g, k in zip(gaps(idx), idx[1:]):
        if g == 2: t += 1
        else: out.append((top, t)); top = k; t = 1
    out.append((top, t)); return out
def bind(top, t):                      # comb run as an F*L product
    n = top + 1 - t
    return F[n] * L[t] if t % 2 else L[n] * F[t]

sieve = bytearray([1]) * (N + 1); sieve[0] = sieve[1] = 0
for i in range(2, math.isqrt(N) + 1):
    if sieve[i]: sieve[i*i::i] = bytearray(len(sieve[i*i::i]))
P = [i for i in range(2, N + 1) if sieve[i]]

print("[1] circ(a,b) == a*b + a*down(b) + b*down(a), all a,b<=300:",
      all(circ(a, b) == a*b + a*down(b) + b*down(a) for a in range(1, 301) for b in range(1, 301)))
print("[2] every comb run (top k, t teeth) == F_{k+1-t}L_t (t odd) / L_{k+1-t}F_t (t even), n<=%d:" % N,
      all(bind(top, t) == val([top - 2*i for i in range(t)]) for n in range(1, N + 1) for top, t in runs(zeck(n))))
print("[3] primes <= N that are a pure comb of >=3 teeth:",
      [p for p in P if len(runs(zeck(p))) == 1 and len(zeck(p)) >= 3])
print("[4] single-run primes <= N:", [p for p in P if len(runs(zeck(p))) == 1])
print("[5] primes by number of comb runs:", sorted(Counter(len(runs(zeck(p))) for p in P).items()))
# two-tooth words F_k + F_{k-g}: which gaps g ever give a prime (k<=115 keeps isprime deterministic)
from sympy import isprime
print("[6] gaps g<40 with some prime F_k+F_{k-g}, k<=115:",
      [g for g in range(2, 40) if any(isprime(F[k] + F[k - g]) for k in range(g + 2, 116))])
# Knuth circle-composites: n = circ(a,b), a,b >= 2
S = set()
for a in range(2, N):
    if circ(a, 2) > N: break
    for b in range(a, N):
        v = circ(a, b)
        if v > N: break
        S.add(v)
print("[7] F_k circ-composite for all 6<=k with F_k<=N:", all(F[k] in S for k in range(6, 400) if F[k] <= N))
for M in (2500, 5000, 10000, 20000, 40000):
    if M > N: break
    print("[8] N=%d circ-composite: all %d/%d  odd %d/%d  primes %d/%d" % (M,
          sum(1 for n in range(2, M + 1) if n in S), M - 1,
          sum(1 for n in range(3, M + 1, 2) if n in S), (M - 1) // 2,
          sum(1 for p in P if p <= M and p in S), sum(1 for p in P if p <= M)))
