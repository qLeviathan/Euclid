#!/usr/bin/env python3
"""
ELEMENTS BOOK VII -- THE DARK CHANNEL AS DETECTOR

NOMENCLATURE
    N           the non-negative integers.
    digit       an element of {0,1}.
    word        a tuple of digits, read LEFT to RIGHT as descending Fibonacci
                index: position 0 carries F_{w+1}, the final position carries
                F_2.  Max index left, min index right; floor cell is F_2.
    admissible  a word containing no two adjacent 1 digits (fibbinary /
                Zeckendorf-canonical).
    A_w         the set of admissible words of width w.  |A_w| = F_{w+2}.
    W_w         the total count of 1 digits summed over all of A_w.
    flip        replacement of exactly one digit of a word by its complement.
    alphabet    a chosen subset of A_w of size q, one code per source symbol.
    silent      a flip carrying an assigned code to another assigned code.
    caught      a flip carrying an assigned code either out of A_w
                (constraint-caught) or to an admissible but unassigned code
                (table-caught).

POSTULATE
    No base-2 place value, no shifts, no masks.  Words are digit tuples;
    values are sums of Fibonacci weights.  All census figures are exact
    integers; all rates are exact rationals.  Nothing is sampled.

PROPOSITIONS
    I.    |A_w| = F_{w+2}, verified by exhaustive construction.
    II.   Every admissible word is the Zeckendorf form of its own value, and
          the map word -> value is a bijection A_w -> {0 .. F_{w+2}-1}.
    III.  Flips 1->0 are never constraint-caught.  Flips 0->1 are
          constraint-caught exactly when a neighbouring digit is 1.
    IV.   Over the whole of A_w, constraint-caught flips number
          w*F_{w+2} - 2*W_w.
    V.    For an alphabet of size q < F_{w+2}, the F_{w+2} - q spare codes
          convert further flips from silent to table-caught, and the choice
          of which codes to spare admits a strict best and worst.
    VI.   The minimal width carrying q symbols is the least w with
          F_{w+2} >= q; for q = 16 that width is 6, against 4 for binary.

Run:  python3 elements_book7_detection.py
"""

from fractions import Fraction
from itertools import combinations
import json
import sys

# ---------------------------------------------------------------- basis

def fib_upto(k):
    """F_1..F_k with F_1 = F_2 = 1.  Returned 1-indexed (index 0 unused)."""
    f = [0, 1, 1]
    while len(f) <= k:
        f.append(f[-1] + f[-2])
    return f


def weights(w, F):
    """Fibonacci weight of each position, max index LEFT, floor F_2 RIGHT."""
    return tuple(F[i] for i in range(w + 1, 1, -1))


# ------------------------------------------------------- admissible set

def admissible(w):
    """All width-w admissible words, ascending by Zeckendorf value.

    Built by the recurrence itself: a word of width w is either a word of
    width w-1 with 0 prepended, or a word of width w-2 with 1,0 prepended.
    No integer enumeration, no masks.
    """
    if w == 0:
        return [()]
    if w == 1:
        return [(0,), (1,)]
    smaller = admissible(w - 1)
    two_smaller = admissible(w - 2)
    out = [(0,) + t for t in smaller] + [(1, 0) + t for t in two_smaller]
    return sorted(out, key=lambda t: value(t, WCACHE[w]))


def value(word, wt):
    return sum(d * f for d, f in zip(word, wt))


def is_admissible(word):
    return all(not (a and b) for a, b in zip(word, word[1:]))


def flips(word):
    for i in range(len(word)):
        yield i, word[:i] + (1 - word[i],) + word[i + 1:]


# --------------------------------------------------------- Props I--IV

def census(w, F):
    wt = weights(w, F)
    A = admissible(w)

    # Prop I
    assert len(A) == F[w + 2], f"width {w}: |A| = {len(A)} != F_{w+2} = {F[w+2]}"
    assert len(set(A)) == len(A)
    assert all(is_admissible(t) for t in A)

    # Prop II -- bijection onto 0..F_{w+2}-1, no gaps, no collisions
    vals = sorted(value(t, wt) for t in A)
    assert vals == list(range(F[w + 2])), f"width {w}: value map is not a bijection"

    W = sum(sum(t) for t in A)

    # Prop III/IV -- exhaustive, not by formula
    total = 0
    caught = 0
    for t in A:
        for _, u in flips(t):
            total += 1
            if not is_admissible(u):
                caught += 1

    assert total == w * F[w + 2]
    assert caught == w * F[w + 2] - 2 * W, "Prop IV closed form disagrees with census"

    return {
        "width": w,
        "admissible": F[w + 2],
        "total_ones": W,
        "flips_total": total,
        "constraint_caught": caught,
        "rate": Fraction(caught, total),
    }


# ------------------------------------------------------------- Prop V

def selection_scan(w, q, F, exhaustive_limit=200000):
    """Detection census for an alphabet of q codes drawn from A_w.

    Returns the lexicographic-first selection alongside the best and worst
    achievable, by exhaustive search over which codes to spare when the
    search space permits.
    """
    wt = weights(w, F)
    A = admissible(w)
    n = len(A)
    if q > n:
        return None
    idx = {t: i for i, t in enumerate(A)}

    # For each code, the set of admissible codes one flip away.
    nbr = []
    for t in A:
        s = set()
        for _, u in flips(t):
            j = idx.get(u)
            if j is not None:
                s.add(j)
        nbr.append(s)

    spare_count = n - q

    def score(assigned):
        """(caught, silent) over flips originating at assigned codes."""
        caught = silent = 0
        for i in assigned:
            adm = nbr[i]
            silent += len(adm & assigned)
            caught += w - len(adm & assigned)
        return caught, silent

    lex = frozenset(range(q))  # spare the q..n-1 tail, i.e. highest values
    results = {"lex_first": score(lex)}

    n_subsets = 1
    for k in range(spare_count):
        n_subsets = n_subsets * (n - k) // (k + 1)

    if n_subsets <= exhaustive_limit:
        best = None
        worst = None
        all_i = set(range(n))
        for spare in combinations(range(n), spare_count):
            assigned = frozenset(all_i - set(spare))
            c, s = score(assigned)
            if best is None or c > best[0]:
                best = (c, s, spare)
            if worst is None or c < worst[0]:
                worst = (c, s, spare)
        results["best"] = (best[0], best[1])
        results["best_spared"] = [_render(A[i]) for i in best[2]]
        results["worst"] = (worst[0], worst[1])
        results["exhaustive"] = True
        results["subsets_searched"] = n_subsets
    else:
        results["exhaustive"] = False
        results["subsets_searched"] = n_subsets

    results["width"] = w
    results["alphabet"] = q
    results["spare"] = spare_count
    results["flips_total"] = q * w
    return results


def _render(word):
    return "".join(str(d) for d in word)


def min_width(q, F):
    w = 1
    while F[w + 2] < q:
        w += 1
    return w


# --------------------------------------------------------------- main

WCACHE = {}

def main():
    WMAX = 12
    F = fib_upto(WMAX + 4)
    for w in range(WMAX + 1):
        WCACHE[w] = weights(w, F)

    print(__doc__.split("Run:")[0].rstrip())
    print()
    print("=" * 74)
    print("PROP I--IV.  CONSTRAINT-CAUGHT SINGLE FLIPS OVER THE WHOLE OF A_w")
    print("=" * 74)
    print(f"{'w':>3} {'|A_w|':>7} {'W_w':>7} {'flips':>8} {'caught':>8}  {'rate':>12}")
    rows = []
    for w in range(3, WMAX + 1):
        r = census(w, F)
        rows.append(r)
        print(f"{r['width']:>3} {r['admissible']:>7} {r['total_ones']:>7} "
              f"{r['flips_total']:>8} {r['constraint_caught']:>8}  "
              f"{str(r['rate']):>12}")

    print()
    print("  Prop IV:  caught = w*F_{w+2} - 2*W_w   (verified exhaustively above)")
    print("  Limit  :  the 1-density of A_w tends to (5-sqrt5)/10, so the rate")
    print("            tends to 1 - 2(5-sqrt5)/10 = 1/sqrt5.  Every row is exact;")
    print("            the limit is an identity, not a measurement.")

    print()
    print("=" * 74)
    print("PROP VI.  MINIMAL WIDTH AGAINST BINARY, FOR AN ALPHABET OF q")
    print("=" * 74)
    print(f"{'q':>5} {'binary':>7} {'fibb w':>7} {'|A_w|':>7} {'spare':>6} {'storage':>9}")
    for q in (4, 16, 256):
        w = min_width(q, F)
        b = 1
        while (1 << b) < q:
            b += 1
        print(f"{q:>5} {b:>7} {w:>7} {F[w+2]:>7} {F[w+2]-q:>6} "
              f"{str(Fraction(w, b)):>9}")

    print()
    print("=" * 74)
    print("PROP V.  SPARE CODES CONVERT SILENT FLIPS TO TABLE-CAUGHT")
    print("=" * 74)
    sel_rows = []
    for (w, q) in ((6, 16), (5, 8), (7, 16), (8, 16), (4, 4), (3, 4)):
        r = selection_scan(w, q, F)
        if r is None:
            continue
        sel_rows.append(r)
        lex_c, lex_s = r["lex_first"]
        tot = r["flips_total"]
        line = (f"  w={w} q={q}  spare={r['spare']}  flips={tot}\n"
                f"      lex-first : caught {lex_c:>4}/{tot}  "
                f"= {Fraction(lex_c, tot)}   silent {lex_s}")
        if r.get("exhaustive"):
            b_c, b_s = r["best"]
            wo_c, wo_s = r["worst"]
            line += (f"\n      best      : caught {b_c:>4}/{tot}  "
                     f"= {Fraction(b_c, tot)}   silent {b_s}"
                     f"\n      worst     : caught {wo_c:>4}/{tot}  "
                     f"= {Fraction(wo_c, tot)}   silent {wo_s}"
                     f"\n      searched  : {r['subsets_searched']} subsets, exhaustive"
                     f"\n      best spares: {' '.join(r['best_spared'])}")
        else:
            line += (f"\n      exhaustive search skipped "
                     f"({r['subsets_searched']} subsets)")
        print(line)
        print()

    headline = next(r for r in sel_rows if r["width"] == 6 and r["alphabet"] == 16)
    base = next(r for r in rows if r["width"] == 6)
    print("=" * 74)
    print("POROISM")
    print("=" * 74)
    print(f"""
  Width 6 carries a 16-symbol alphabet in F_8 = 21 admissible codes, at
  3/2 the storage of a 4-bit binary slot.

  Over all 21 codes, {base['constraint_caught']} of {base['flips_total']} single flips leave the admissible
  set: rate {base['rate']}.  Assigning only 16 leaves {headline['spare']} spare codes, and flips
  into a spare are caught by the decode table.  Best selection catches
  {headline['best'][0]} of {headline['flips_total']} = {Fraction(headline['best'][0], headline['flips_total'])}; the lexicographic-first selection
  catches {headline['lex_first'][0]}.  The gap between best and worst is the free variable.

  The paper's claim: 3/2 storage buys {Fraction(headline['best'][0], headline['flips_total'])} single-flip detection at zero
  runtime cost, and the selection of 16 from 21 trades detection against
  reconstruction error -- a frontier, not a constant.
""")

    receipt = {
        "book": "VII",
        "subject": "fibbinary dark channel as single-flip detector",
        "basis": "F_1 = F_2 = 1; word read max-index LEFT, floor F_2 RIGHT",
        "census": [
            {k: (str(v) if isinstance(v, Fraction) else v) for k, v in r.items()}
            for r in rows
        ],
        "selection": [
            {
                "width": r["width"], "alphabet": r["alphabet"], "spare": r["spare"],
                "flips_total": r["flips_total"],
                "lex_first_caught": r["lex_first"][0],
                "lex_first_silent": r["lex_first"][1],
                "best_caught": r.get("best", (None, None))[0],
                "worst_caught": r.get("worst", (None, None))[0],
                "exhaustive": r.get("exhaustive", False),
                "subsets_searched": r["subsets_searched"],
            }
            for r in sel_rows
        ],
        "verification": "exhaustive; no sampling, no floating point, no hashing",
    }
    with open("book7_receipt.json", "w") as fh:
        json.dump(receipt, fh, indent=2)
    print("  receipt written: book7_receipt.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
