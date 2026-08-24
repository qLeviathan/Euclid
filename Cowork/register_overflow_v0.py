"""register_overflow_v0 — how wide must the fixed register be, with margin.

The hardware register (canonicalizer.sv, DualRailBatch, and the `reg` used in
cowork_harness.py's qa/uart stages) is FIXED WIDTH: W cells, shells
SHELL_LO..SHELL_LO+W-1. cowork_harness.py's own accumulate loop does this:

    for k in res["shells"]:
        if k - SHELL_LO < W_REG:
            reg |= 1 << (k - SHELL_LO)

Any settled shell at or above SHELL_LO+W_REG is SILENTLY DROPPED, not
flagged. That's the real overflow risk: not that the register errors out,
but that it quietly loses a bit and nothing downstream notices.

This harness reruns the identical accumulate-and-canonicalize loop against
algebra.zeckendorf.canonicalize, which is UNBOUNDED (Python ints, no width
clamp), over a real corpus stream, and tracks the true top shell the settled
state reaches at every step. For each candidate width it reports the first
token index (if any) at which the fixed-width register would have dropped a
bit — the actual, measured margin, not a guess.
"""
import json, os, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
for cand in (os.path.join(HERE, "..", "Anthropic"), "/tmp/mw", os.path.join(HERE, "..")):
    if os.path.isdir(os.path.join(cand, "euclid")):
        ROOT = cand; sys.path.insert(0, cand); break

from euclid.algebra.zeckendorf import encode_value, canonicalize, SHELL_LO, validate

CORPUS = os.path.join(ROOT, "euclid", "results", "slice40m.bits")
OUT = os.path.join(HERE, "results"); os.makedirs(OUT, exist_ok=True)

# Candidates: 24 = the max ADDRESS any single token reaches (zero margin —
# the current per-token ceiling); 45 = W_REG already in use by
# cowork_harness.py; 64 = DualRailBatch's W; 89/144 = Fibonacci steps beyond.
CANDIDATES = (24, 32, 45, 64, 89, 144)
N_TOKENS = int(sys.argv[1]) if len(sys.argv) > 1 else 2_000_000

def run():
    mm = np.memmap(CORPUS, dtype=np.uint16, mode="r")
    ids = mm[:N_TOKENS]
    M = {}
    top_hist = np.zeros(N_TOKENS, dtype=np.int32)
    occ_hist = np.zeros(N_TOKENS, dtype=np.int32)
    firings_hist = np.zeros(N_TOKENS, dtype=np.int32)
    overflow_at = {W: None for W in CANDIDATES}
    peak_shell = 0
    t0 = time.time()
    for i in range(N_TOKENS):
        t = int(ids[i])
        for k in encode_value(t + 1):
            M[k] = M.get(k, 0) + 1
        M, ev = canonicalize(M)
        top = max(M) if M else 0
        peak_shell = max(peak_shell, top)
        top_hist[i] = top
        occ_hist[i] = len(M)
        firings_hist[i] = len(ev)
        for W in CANDIDATES:
            if overflow_at[W] is None and top >= SHELL_LO + W:
                overflow_at[W] = i
        if i and i % 500_000 == 0:
            print(f"  {i:,}/{N_TOKENS:,}  peak_shell={peak_shell}  "
                  f"elapsed={time.time()-t0:.1f}s", flush=True)
    assert validate(M), "final state not canonical — reference implementation bug"
    dt = time.time() - t0

    return dict(
        corpus=CORPUS, tokens=N_TOKENS, seconds=round(dt, 1),
        tokens_per_s=int(N_TOKENS / dt),
        peak_shell_ever=int(peak_shell),
        min_safe_width=int(peak_shell - SHELL_LO + 1),
        mean_top_shell=round(float(top_hist.mean()), 3),
        p99_top_shell=float(np.percentile(top_hist, 99)),
        mean_occupancy=round(float(occ_hist.mean()), 3),
        max_occupancy=int(occ_hist.max()),
        mean_firings_per_token=round(float(firings_hist.mean()), 3),
        max_firings_single_token=int(firings_hist.max()),
        candidates=[
            dict(W=W, register_shells=f"{SHELL_LO}..{SHELL_LO+W-1}",
                 first_overflow_token=overflow_at[W],
                 safe_over_full_run=(overflow_at[W] is None),
                 margin_shells=int((SHELL_LO + W - 1) - peak_shell))
            for W in CANDIDATES],
        reading=(
            f"Peak settled shell over {N_TOKENS:,} tokens was {peak_shell} "
            f"(register needs >= {peak_shell - SHELL_LO + 1} cells to never drop a "
            f"bit on this run). Occupancy stayed low (mean {occ_hist.mean():.1f}, "
            f"max {int(occ_hist.max())}) — width is not bounded by HOW MANY cells "
            f"are lit at once, it's bounded by HOW HIGH a single carry chain can "
            f"climb. That number only grows with more tokens; it is not "
            f"self-limiting, so any fixed W is a bet that a longer run won't beat "
            f"it. 'Always use a larger register' is the correct instinct — the "
            f"question is how much larger, which is what the candidates table "
            f"prices in real LUTs (see width_sweep.sh)."))

if __name__ == "__main__":
    r = run()
    print(json.dumps({k: v for k, v in r.items() if k != "candidates"}, indent=1))
    for c in r["candidates"]:
        print(" ", c)
    json.dump(r, open(os.path.join(OUT, "register_overflow.json"), "w"), indent=1)
    print("wrote results/register_overflow.json")
