"""free_run_m2_expanded — the third answer: suite law, expanded reference (M-2X).

THE QUESTION THIS ANSWERS. "Expand the reference dataset, or keep the frozen
one?" Both, and measure the difference: the two frozen arms (euclid
live-first @1M; suite ladder @1M) stay as controls, and THIS arm expands the
reference 32x by serving candidates from the bidirectional FM corpus pack —
the M-2C substrate whose candidate dicts are parity-proven against the
n-gram tables (1,596/1,596 exact). The dict ladder cannot expand (measured
3,300 B/token exact-only => 2M does not fit this container); the pack holds
32M tokens in ~230 MB per direction at 7.31 B/token. This run IS the pack's
first production serve.

LAW (identical to free_run_m2 — only the memory differs).
  candidates   FM backoff: for k = 8..1, the band of history[-k:] in the
               reverse index; first non-empty band's histogram is the
               candidate dict (resolver-ordered: count desc, id asc).
               Root fallback = the tape's unigram counts.
  interaction  every top-count candidate physically settled on the run's
               fabric under all legal schedules.
  resolution   depth, support, measured activity, cycles, token id.
  commit       winner lands under its best schedule.
  memory       FROZEN: the pack is immutable by construction; no live tier.

REFERENCE DATA, DISJOINT BY CONSTRUCTION. tape = corpus[6,000,000 :
38,000,000) — the prompt region [5,000,000, 5,025,600) precedes it and
never enters the pack (the [0,32M) calibration pack would have contained
the prompts; it is NOT used here). Novelty vs the reference is
FMCount(window) == 0 — the pack replacing the train8 array, in production.

DATA SOURCE. corpus /tmp/mw/corpus/slice800m.bits (nested sha256-anchored
prefix of caslo_bits/store10bt/corpus.bits, gpt2 u16); prompts p at
5,000,000 + 256p, length 64, p = 0..99 — the frozen M-2 prompt protocol.
"""
from __future__ import annotations

import gzip, json, os, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "src"))
sys.path.insert(0, "/tmp/mw")

import numpy as np
from caslo_lm.generation.interact import interact_candidate
from caslo_lm.generation.resolve import resolve
from caslo_live.canonicalizer import Canonicalizer
from euclid.memory.fmindex import FMIndex, BidirectionalPack

from free_run_m2 import commit, positions_of, loop_period, onset_of, \
    CORPUS, PROMPT_AT, PROMPT_LEN, STEPS, WIDTH, TEMPORAL_BASE, TIE_CAP

PACKS = "/tmp/mw/out/packs"
TAPE_LO, TAPE_HI = 6_000_000, 38_000_000
OUT = os.path.join(ROOT, "results")


class PackMemory:
    """FM-pack serving with the ladder's exact-backoff semantics."""

    def __init__(self, pack: BidirectionalPack, root_counts):
        self.pack = pack
        self.root = tuple(sorted(root_counts.items(),
                                 key=lambda kv: (-kv[1], kv[0])))

    def serve(self, hist):
        for k in range(min(8, len(hist)), 0, -1):
            d = self.pack.right_extensions(hist[-k:])
            if d:
                ranked = tuple(sorted(d.items(),
                                      key=lambda kv: (-kv[1], kv[0])))
                return f"F{k}", k, ranked
        return "0", 0, self.root


def run_one(prompt, mem: PackMemory, sink):
    fabric = Canonicalizer(WIDTH)
    for t in prompt:
        commit(fabric, int(t), "simultaneous")
    hist = list(prompt)
    steps = []
    for _ in range(STEPS):
        arm, depth, ranked = mem.serve(hist[-8:])
        top = ranked[0][1]
        ties = [c for c in ranked if c[1] == top]
        capped = len(ties) > TIE_CAP
        ties = ties[:TIE_CAP]
        cur = fabric.snapshot()
        inter = [interact_candidate(cur, tok, cnt, depth, WIDTH,
                                    TEMPORAL_BASE) for tok, cnt in ties]
        win = resolve(inter)
        y = win.token_id
        cm = commit(fabric, y, win.best_schedule)
        hist.append(y)
        rec = dict(t=len(hist) - 1, y=y, arm=arm, n_cands=len(ranked),
                   tie=len(ties), tie_capped=capped,
                   phys_decided=(len(ties) > 1 and y != ties[0][0]),
                   schedule=win.best_schedule, activity=win.activity_proxy,
                   **cm)
        steps.append(rec)
        sink(rec)
    return hist[len(prompt):], steps


if __name__ == "__main__":
    n_prompts = int(sys.argv[1]) if len(sys.argv) > 1 else 100
    mm = np.memmap(CORPUS, dtype=np.uint16, mode="r")
    last_prompt_end = PROMPT_AT + (n_prompts - 1) * (PROMPT_LEN * 4) + PROMPT_LEN
    assert last_prompt_end <= TAPE_LO, "prompt region must precede the tape"
    t0 = time.time()
    pack = BidirectionalPack(
        FMIndex.load(os.path.join(PACKS, "fm_fwd_clean32m.bin")),
        FMIndex.load(os.path.join(PACKS, "fm_rev_clean32m.bin")),
        TAPE_HI - TAPE_LO)
    counts = np.bincount(mm[TAPE_LO:TAPE_HI], minlength=50257)
    root = {int(i): int(c) for i, c in enumerate(counts) if c}
    mem = PackMemory(pack, root)
    print(f"pack loaded: {round(time.time()-t0,1)}s", flush=True)

    tracef = gzip.open(os.path.join(OUT, "free_run_m2x.ndjson.gz"), "wt")
    runs = []
    t0 = time.time()
    for p in range(n_prompts):
        a = PROMPT_AT + p * (PROMPT_LEN * 4)
        prompt = [int(x) for x in mm[a:a + PROMPT_LEN]]
        tracef.write(json.dumps({"run": p, "prompt": prompt}) + "\n")
        gen, steps = run_one(prompt, mem,
                             lambda d: tracef.write(json.dumps(
                                 {"run": p, **d},
                                 separators=(",", ":")) + "\n"))
        novel = sum(1 for i in range(len(gen) - 7)
                    if pack.novel([int(x) for x in gen[i:i + 8]]))
        nov_train = novel / max(1, len(gen) - 7)
        pw = set(tuple(prompt[i:i + 8]) for i in range(len(prompt) - 7))
        ctx = list(prompt); fp = []
        for y in gen:
            ctx.append(y); fp.append(tuple(ctx[-8:]) in pw)
        runs.append(dict(
            p=p, emitted=len(gen),
            loop_period=loop_period(gen), onset=onset_of(prompt, gen),
            novelty_training=round(nov_train, 4),
            novelty_prompt=round(1.0 - sum(fp) / max(1, len(fp)), 4),
            distinct_ratio=round(len(set(gen)) / max(1, len(gen)), 3),
            phys_decided=sum(s["phys_decided"] for s in steps),
            ties_gt1=sum(1 for s in steps if s["tie"] > 1),
            arms={}))
        for s in steps:
            runs[-1]["arms"][s["arm"]] = runs[-1]["arms"].get(s["arm"], 0) + 1
        if (p + 1) % 10 == 0:
            print(f"{p+1}/{n_prompts} ({(time.time()-t0)/(p+1):.2f}s/run)",
                  flush=True)
    tracef.close()

    replay_ok = True
    for p in range(min(3, n_prompts)):
        a = PROMPT_AT + p * (PROMPT_LEN * 4)
        prompt = [int(x) for x in mm[a:a + PROMPT_LEN]]
        g1, _ = run_one(prompt, mem, lambda d: None)
        g2, _ = run_one(prompt, mem, lambda d: None)
        replay_ok &= (g1 == g2)

    loops = [r for r in runs if r["loop_period"] > 0]
    onsets = sorted(r["onset"] for r in runs if r["onset"] is not None)
    arm_tot = {}
    for r in runs:
        for k, v in r["arms"].items():
            arm_tot[k] = arm_tot.get(k, 0) + v
    summary = dict(
        basis="suite law + FM corpus pack (frozen, disjoint tape "
              "[6M,38M), 32x the ladder arm's reference)",
        prompts=n_prompts, steps=STEPS,
        reference_tokens=TAPE_HI - TAPE_LO,
        full_length_rate=round(sum(1 for r in runs
                                   if r["emitted"] == STEPS) / len(runs), 4),
        looping_runs=len(loops),
        loop_rate=round(len(loops) / len(runs), 4),
        loop_period_median=(int(np.median([r["loop_period"] for r in loops]))
                            if loops else None),
        onset_median=(onsets[len(onsets) // 2] if onsets else None),
        runs_with_echo=len(onsets),
        novelty_training_mean=round(float(np.mean(
            [r["novelty_training"] for r in runs])), 4),
        novelty_prompt_mean=round(float(np.mean(
            [r["novelty_prompt"] for r in runs])), 4),
        distinct_ratio_mean=round(float(np.mean(
            [r["distinct_ratio"] for r in runs])), 3),
        ties_gt1_total=int(sum(r["ties_gt1"] for r in runs)),
        phys_decided_total=int(sum(r["phys_decided"] for r in runs)),
        arms_total=arm_tot,
        replay_exact_3=bool(replay_ok),
        seconds=round(time.time() - t0, 1),
        runs=runs)
    json.dump(summary, open(os.path.join(OUT, "free_run_m2x.json"), "w"),
              indent=1)
    print(json.dumps({k: v for k, v in summary.items() if k != "runs"},
                     indent=1))
