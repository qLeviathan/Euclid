"""overlay_control_v0 — the intervention that tests the loop-autopsy mechanism.

This is a MEASUREMENT CONTROL in the sense of Gate M-1's controls: the frozen
architecture is untouched; one clause of the M-2 instrument is removed per arm
and the consequence is measured. Nothing here is a candidate design change.

DEFINITIONS (each term before use).
  baseline   the M-2 instrument exactly as run: live overlay seeded from the
             prompt, REBUILT from the full context every 32 emissions, so the
             run's own emissions enter the live tier at each rebuild.
             (Read from results/free_run/summary.json; not re-run.)
  frozen     identical computation with the rebuild clause removed: the live
             overlay holds the prompt's windows only, for the whole run.
             Emissions never enter any store.
  none       identical computation with no live overlay at all: retrieval
             consults long-term memory only, then the pooled arm.
  onset t*   the first emission step whose trailing 8-token window equals a
             window already present in the same run's context (the autopsy's
             definition, unchanged).
  loop p     the smallest period p <= 96 with the final 3p emissions
             p-periodic (free_run_v0.loop_period, unchanged).

THE HYPOTHESIS DECOMPOSED. The autopsy measured that after onset the orbit is
served 99.5% from the live tier at order 8 with a unique continuation — and
concluded the overlay replays the run's own past. That conclusion bundles
three candidate mechanisms this control separates:
  H1 rebuild re-absorption   emissions indexed at rebuilds lock the orbit.
                             Removed in FROZEN and NONE.
  H2 prompt-overlay capture  the prompt's own windows, consulted first,
                             capture generation before any rebuild.
                             Present in FROZEN, removed in NONE.
  H3 resolver determinism    retrieval+resolution is a deterministic map of
                             the trailing window over frozen stores, so any
                             repeated window closes a cycle regardless of arm.
                             Present in all three arms.
PREDICTIONS. If H1 dominates: frozen loop rate falls far below the baseline's
500/500. If H2 dominates: frozen still loops (echoing the prompt), none does
not. If H3 dominates: all three arms loop at comparable rates and the
attractor belongs to the resolver law itself, not to self-observation.

DATA SOURCE (identical to the M-2 run and carried into the output).
  corpus     /tmp/mw/corpus/slice800m.bits (nested sha256-anchored prefix of
             caslo_bits/store10bt/corpus.bits, gpt2 u16)
  training   token offsets [0, 2,000,000)
  prompts    offsets 5,000,000 + 256p, length 64, p = 0..N-1 (same prompts
             as the baseline rows they are paired with)
"""
import json, os, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from free_run_v0 import (Memory, retrieve, seed_state, settle, encode_value,
                         SHELL_LO, build_pool_memory, pool_lookup, loop_period,
                         novelty, CORPUS, N_TRAIN, PROMPT_AT, PROMPT_LEN,
                         STEPS, K)
from euclid.bench import guard_holdout
from euclid.corpus import tokenizer as tok

FR = os.path.join(HERE, "results", "free_run")


def run_arm(prompt, M, pid, tabs, pcodes, mode):
    """The M-2 step loop with the overlay clause set by `mode`.
    Physics identical: every emission is deposited and settled with the same
    assertions; geometry is measured, never consulted."""
    assert mode in ("frozen", "none")
    st = seed_state(list(prompt))
    ov = None
    if mode == "frozen":
        ov = Memory(K); ov.observe(list(prompt))
    ctx = list(prompt)
    reg = 0
    steps = []                                # (arm, order, tie) per emission
    for _ in range(STEPS):
        r = retrieve(st, M, ov)
        cands, arm, order = r["candidates"], r["tier"], r["order"]
        if not cands:
            got, k = pool_lookup(ctx, pid, tabs, pcodes)
            if got:
                cands, arm, order = got, "pool", k
        if not cands:
            break
        cmax = max(cands.values())
        tie = sum(1 for v in cands.values() if v == cmax)
        y = min(u for u, v in cands.items() if v == cmax)
        tok_shells = encode_value(y + 1)
        live = [k2 for k2 in range(SHELL_LO, SHELL_LO + 64)
                if (reg >> (k2 - SHELL_LO)) & 1]
        res = settle(sorted(live + tok_shells))
        assert res["omega_valid"] and res["f_conserved"]
        reg = 0
        for k2 in res["shells"]:
            assert k2 - SHELL_LO < 64, f"register overflow at shell {k2}"
            reg |= 1 << (k2 - SHELL_LO)
        st = st.commit(y)
        ctx.append(y)
        steps.append((arm, order, tie))
    return ctx[len(prompt):], steps


def onset_of(prompt, gen):
    """First emission index whose trailing 8-window already occurred; None if
    no self-echo within the run (the autopsy's definition)."""
    ctx = list(prompt)
    seen = set()
    for i in range(8, len(ctx) + 1):
        seen.add(tuple(ctx[i - 8:i]))
    for j, y in enumerate(gen):
        ctx.append(y)
        w = tuple(ctx[-8:])
        if w in seen:
            return j
        seen.add(w)
    return None


def aggregate(rows, train8):
    n = len(rows)
    loops = [r for r in rows if r["loop_period"] > 0]
    onsets = sorted(r["onset"] for r in rows if r["onset"] is not None)
    return dict(
        runs=n,
        looping_runs=len(loops),
        loop_rate=round(len(loops) / n, 4),
        loop_period_median=(int(np.median([r["loop_period"] for r in loops]))
                            if loops else None),
        runs_with_echo_onset=len(onsets),
        onset_median=(onsets[len(onsets) // 2] if onsets else None),
        emitted_mean=round(float(np.mean([r["emitted"] for r in rows])), 1),
        novel8_mean=round(float(np.mean([r["novel8"] for r in rows])), 4),
        distinct_ratio_mean=round(float(np.mean([r["distinct_ratio"]
                                                 for r in rows])), 3),
        arms_total={a: int(sum(r["arms"].get(a, 0) for r in rows))
                    for a in ("live", "longterm", "pool")})


def bytecheck(N):
    """Compare the FROZEN arm's emissions against the baseline trace, token
    for token. Byte-identity in a run proves every overlay rebuild in that
    run was causally inert for the emitted sequence — the strongest possible
    form of the H1 refutation. Updates overlay_control.json in place."""
    import gzip
    base_gen = {}
    for line in gzip.open(os.path.join(FR, "trace.ndjson.gz"), "rt"):
        r = json.loads(line)
        if r["run"] >= N:
            break
        if "y" in r:
            base_gen.setdefault(r["run"], []).append(r["y"])
    mm = np.memmap(CORPUS, dtype=np.uint16, mode="r")
    train = [int(x) for x in mm[:N_TRAIN]]
    M = Memory(K=K).observe(train)
    pid, tabs, pcodes = build_pool_memory(train, 50257)
    same = []
    for p in range(N):
        a = PROMPT_AT + p * (PROMPT_LEN * 4)
        prompt = [int(x) for x in mm[a:a + PROMPT_LEN]]
        gen, _ = run_arm(prompt, M, pid, tabs, pcodes, "frozen")
        same.append(gen == base_gen[p])
    out = json.load(open(os.path.join(FR, "overlay_control.json")))
    out["frozen_equals_baseline"] = dict(
        runs=N, identical=int(sum(same)),
        note="frozen arm re-run and compared token-for-token against the "
             "baseline trace; identical runs had every rebuild causally "
             "inert for the emitted sequence")
    json.dump(out, open(os.path.join(FR, "overlay_control.json"), "w"), indent=1)
    print(f"frozen == baseline in {sum(same)}/{N} runs")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "bytecheck":
        bytecheck(int(sys.argv[2]) if len(sys.argv) > 2 else 40)
        sys.exit(0)
    N = int(sys.argv[1]) if len(sys.argv) > 1 else 40
    base = json.load(open(os.path.join(FR, "summary.json")))
    assert len(base["runs"]) >= N, "baseline summary has fewer runs than N"
    mm = np.memmap(CORPUS, dtype=np.uint16, mode="r")
    guard_holdout(N_TRAIN, PROMPT_AT, 0)
    train = [int(x) for x in mm[:N_TRAIN]]
    t0 = time.time()
    M = Memory(K=K).observe(train)
    pid, tabs, pcodes = build_pool_memory(train, 50257)
    ta = np.asarray(train, dtype=np.uint16)
    tw = np.lib.stride_tricks.sliding_window_view(ta, 8)
    train8 = np.sort(np.ascontiguousarray(tw).view(
        np.dtype((np.void, 16))).ravel())
    build_s = round(time.time() - t0, 1)

    arms_out, paired = {}, []
    for p in range(N):
        a = PROMPT_AT + p * (PROMPT_LEN * 4)
        prompt = [int(x) for x in mm[a:a + PROMPT_LEN]]
        row = dict(p=p, baseline_period=base["runs"][p]["loop_period"])
        for mode in ("frozen", "none"):
            gen, steps = run_arm(prompt, M, pid, tabs, pcodes, mode)
            nov, _ = novelty(gen, train8)
            arm_counts = {}
            for (arm, _, _) in steps:
                arm_counts[arm] = arm_counts.get(arm, 0) + 1
            rec = dict(p=p, emitted=len(gen), loop_period=loop_period(gen),
                       onset=onset_of(prompt, gen), novel8=round(nov, 4),
                       distinct_ratio=round(len(set(gen)) / max(1, len(gen)), 3),
                       arms=arm_counts)
            if p < 8:
                rec["text_head"] = tok.decode(gen[:40])[:140]
            arms_out.setdefault(mode, []).append(rec)
            row[mode + "_period"] = rec["loop_period"]
            row[mode + "_onset"] = rec["onset"]
        paired.append(row)
        if (p + 1) % 10 == 0:
            print(f"{p+1}/{N}", flush=True)

    agg = {m: aggregate(rows, train8) for m, rows in arms_out.items()}
    base_rows = base["runs"][:N]
    agg["baseline"] = dict(
        runs=N,
        looping_runs=sum(1 for r in base_rows if r["loop_period"] > 0),
        loop_rate=round(sum(1 for r in base_rows if r["loop_period"] > 0) / N, 4),
        loop_period_median=int(np.median([r["loop_period"] for r in base_rows
                                          if r["loop_period"] > 0])),
        novel8_mean=round(float(np.mean([r["novel8"] for r in base_rows])), 4),
        distinct_ratio_mean=round(float(np.mean([r["distinct_ratio"]
                                                 for r in base_rows])), 3))

    # ---- verdict computed from the numbers, not asserted
    fr, nr = agg["frozen"]["loop_rate"], agg["none"]["loop_rate"]
    br = agg["baseline"]["loop_rate"]
    lines = [f"baseline {br:.0%}, frozen {fr:.0%}, none {nr:.0%} looping."]
    if fr < 0.5 * br:
        lines.append("H1 confirmed: removing rebuild re-absorption alone "
                     "breaks most orbits — self-observation is the driver.")
    elif nr < 0.5 * fr:
        lines.append("H2 confirmed: the prompt-only overlay still captures "
                     "generation; removing the live tier entirely is what "
                     "frees the run — the arbitration order is the driver.")
    else:
        lines.append("H3 stands: all arms loop at comparable rates — the "
                     "attractor belongs to the deterministic resolver map "
                     "over frozen stores, not to self-observation.")
    verdict = " ".join(lines)

    out = dict(
        data_source=dict(
            corpus="/tmp/mw/corpus/slice800m.bits (nested sha256-anchored "
                   "prefix of caslo_bits/store10bt/corpus.bits, gpt2 u16)",
            training_offsets=[0, N_TRAIN],
            prompt_offsets=f"{PROMPT_AT:,} + 256*p, length {PROMPT_LEN}, "
                           f"p = 0..{N-1} (paired with baseline rows)",
            baseline="results/free_run/summary.json (M-2 as run)",
            build_s=build_s),
        arms=agg, paired=paired,
        frozen_runs=arms_out["frozen"][:12], none_runs=arms_out["none"][:12],
        verdict=verdict,
        seconds=round(time.time() - t0, 1))
    json.dump(out, open(os.path.join(FR, "overlay_control.json"), "w"), indent=1)
    print(json.dumps({m: agg[m] for m in ("baseline", "frozen", "none")},
                     indent=1))
    print(verdict)
