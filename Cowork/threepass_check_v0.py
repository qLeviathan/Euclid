"""threepass_check_v0 — triple agreement on a recorded domain.

CLAIM UNDER TEST. For every pair (a, b) in the tested domain,
    threepass.add(Z(a), Z(b))  ==  Z(a + b)  ==  settle(Z(a) ++ Z(b)),
where Z is the greedy Zeckendorf oracle and ++ is multiset union. Three
algorithm families, no shared mechanism past the identities themselves:
  greedy      value-level re-encoding (subtract the largest fit)
  settle      global relaxation (R3 anywhere, then highest pair, fixpoint)
  threepass   three fixed sweeps, constant windows, bounded climbs
Agreement is recorded per family pair; any disagreement prints the pair and
halts the count. The domain, in the estate's confluence style, is stated in
the ledger — claims do not exceed it.

DOMAIN.
  exhaustive   all (a, b) in [0, 600]^2
  structured   a, b drawn from {F(k), F(k)+-1, L(k), 2F(k), F(k)F(j) small}
  random       100,000 pairs, sizes log-spread up to F(85), from a seeded
               integer recurrence (no RNG import; reproducible by anyone)
"""
import json, os, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
for cand in (os.path.join(HERE, "..", "Anthropic"), "/tmp/mw", os.path.join(HERE, "..")):
    if os.path.isdir(os.path.join(cand, "euclid")):
        sys.path.insert(0, cand); break

from euclid.algebra.fibonacci import F, L
from euclid.algebra.zeckendorf import encode_value
from euclid.algebra.threepass import add
from euclid.structure.fabric import settle

def Z(v):
    return encode_value(v) if v else []

def check(a, b):
    tp, ledger = add(Z(a), Z(b))
    gd = Z(a + b)
    st = settle(Z(a) + Z(b))["shells"] if (a or b) else []
    ok = (tp == gd == st)
    return ok, tp, gd, st, ledger

t0 = time.time()
tested = agree = 0
sweep2_firings = 0
max_climbs = 0
fail = None

def run(a, b):
    global tested, agree, sweep2_firings, max_climbs, fail
    ok, tp, gd, st, ledger = check(a, b)
    tested += 1
    agree += ok
    sweep2_firings += ledger["sweep2"]
    max_climbs = max(max_climbs, ledger["climbs"])
    if not ok and fail is None:
        fail = dict(a=a, b=b, threepass=tp, greedy=gd, settle=st)

# exhaustive
E = 600
for a in range(E + 1):
    for b in range(E + 1):
        run(a, b)
exhaustive_n = tested

# structured families
fam = set()
for k in range(2, 80):
    fam.update((F(k), F(k) - 1, F(k) + 1, L(k), 2 * F(k)))
for k in range(2, 20):
    for j in range(2, 20):
        fam.add(F(k) * F(j))
fam = sorted(x for x in fam if 0 <= x < F(88))
for i, a in enumerate(fam):
    b = fam[(i * 7 + 3) % len(fam)]
    run(a, b)
    run(a, a)
structured_n = tested - exhaustive_n

# random, seeded integer recurrence (reproducible, no RNG import)
x = 12345
for i in range(100000):
    x = (x * 1103515245 + 12345) % (1 << 62)
    bits_a = 4 + (x % 56)
    a = x % (1 << bits_a)
    x = (x * 1103515245 + 12345) % (1 << 62)
    bits_b = 4 + (x % 56)
    b = x % (1 << bits_b)
    run(a % F(85), b % F(85))
random_n = tested - exhaustive_n - structured_n

out = dict(
    domain=dict(exhaustive=f"[0,{E}]^2 = {exhaustive_n} pairs",
                structured=structured_n, random=random_n,
                random_recurrence="x <- (1103515245 x + 12345) mod 2^62, "
                                  "seed 12345, sizes to F(85)"),
    tested=tested, agree=agree,
    sweep2_residual_firings=sweep2_firings,
    max_climb_steps_single_add=max_climbs,
    first_failure=fail,
    seconds=round(time.time() - t0, 1),
    verdict=("PASS: threepass == greedy == settle on the whole domain; "
             f"sweep 2 fired {sweep2_firings} times "
             "(zero means sweep 1 + climbs already eliminate all "
             "multiplicity and sweep 2 is purely the verification stage)"
             if fail is None and tested == agree else "FAIL"))
os.makedirs(os.path.join(HERE, "results"), exist_ok=True)
json.dump(out, open(os.path.join(HERE, "results", "threepass_check.json"),
                    "w"), indent=1)
print(json.dumps(out, indent=1))
