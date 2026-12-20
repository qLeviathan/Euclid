"""free_run_m2 — Gate M-2 rerun on the suite basis (M-2S).

WHAT THIS MEASURES. The frozen M-2 ran on the euclid stack: live-overlay-
first tier arbitration, resolution by (count desc, smallest id), geometry
measured but never consulted. THIS experiment reruns the identical closed-
loop protocol on the SUITE'S OWN LAW:

  memory      BackoffLadderMemory (the registered (n,m) ladder), observed
              once over the training span; FROZEN during generation — the
              suite's generation loop does not feed emissions back into
              memory, so there is no live tier at all.
  candidates  ladder.serve(history[-8:]) — highest arm, resolver-ordered.
  interaction every top-count candidate is PHYSICALLY SETTLED against the
              run's fabric under all legal schedules
              (generation.interact.interact_candidate).
  resolution  generation.resolve: deeper context, larger support, then
              LOWER MEASURED ACTIVITY, lower cycles, lower token id.
              Geometry PARTICIPATES here — the tie-break consults the
              evolving physical state, which the euclid law never did.
  commit      the winner lands on the fabric under its best schedule
              (CASLOModel.commit_token semantics, replicated verbatim).

WHY THIS IS THE INTERESTING EXPERIMENT. The M-2 attractor theorem was:
finite prompt-local deterministic resolver => eventual attractor. On the
suite basis the tie-break depends on the FABRIC, which accumulates over the
run — the map is no longer a function of the 8-token tail alone. Whether
the orbit still closes is therefore an open measurement, and the per-step
column `phys_decided` (a support tie resolved by activity, not id) counts
exactly how often the physical state got to choose.

DEVIATIONS FROM THE FROZEN M-2, STATED LOUDLY.
  train = 1,000,000 tokens (not 2M): the ladder's dict tables measure
  ~5,700 B/token with mixed arms (11.4 GB at 2M — does not fit this
  container) and ~3,300 B/token exact-only. mixed=False (the documented
  byte-runtime configuration) is used here for the same reason. The paired
  euclid control at 1M was rerun (cowork results/free_run_1m): 100/100
  loops, period median 32 — train size is not the variable. The FM corpus
  pack stores unbounded-order retrieval at 7.31 B/token, which is the
  standing argument for M-2C replacing all dict tables.

DATA SOURCE. corpus /tmp/mw/corpus/slice800m.bits (nested sha256-anchored
prefix of caslo_bits/store10bt/corpus.bits, gpt2 u16); training [0, 1e6);
prompt p at 5,000,000 + 256p, length 64 — the frozen M-2 prompt protocol.
"""
from __future__ import annotations

import gzip, json, os, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "src"))

import numpy as np
from caslo_lm.memory.backoff_ladder import BackoffLadderMemory
from caslo_lm.generation.interact import interact_candidate
from caslo_lm.generation.resolve import resolve
from caslo_live.canonicalizer import Canonicalizer, state_hash32
from caslo_live.zeckendorf import encode

CORPUS = "/tmp/mw/corpus/slice800m.bits"
N_TRAIN = 1_000_000
PROMPT_AT = 5_000_000
PROMPT_LEN = 64
STEPS = 256
WIDTH = 2048
TEMPORAL_BASE = 32
TIE_CAP = 64                    # interacted ties are id-ascending; a cap
                                # beyond this is recorded per step, never silent
OUT = os.path.join(ROOT, "results")


def positions_of(token_id: int):
    return [TEMPORAL_BASE + i for i, b in enumerate(encode(int(token_id) + 1)) if b]


def commit(fabric: Canonicalizer, token_id: int, schedule: str):
    """CASLOModel.commit_token semantics, replicated verbatim."""
    before = fabric.snapshot()
    pos = positions_of(token_id)
    groups = [pos] if schedule == "simultaneous" else \
        [[p] for p in sorted(pos, reverse=(schedule == "high_to_low"))]
    rules = cycles = 0
    touched = set()
    n_events = 0
    for g in groups:
        if not g:
            continue
        r = fabric.inject_positions(g) if len(g) > 1 else fabric.inject(g[0], 1)
        n_events += len(r.events); rules += r.rules; cycles += r.cycles
        touched.update(r.touched)
    after = fabric.snapshot()
    changed = sum(1 for a, b in zip(before, after) if a != b)
    return dict(rules=rules, cycles=cycles, touched=len(touched),
                events=n_events, changed=changed,
                lit=sum(1 for x in after if x),
                hash=state_hash32(after))


def arm_depth(arm: str) -> int:
    if arm == "0":
        return 0
    if arm.startswith("E"):
        return int(arm[1:])
    return int(arm.split(",")[1].rstrip(")"))      # M(e,span) -> span


def run_one(prompt, ladder, sink):
    fabric = Canonicalizer(WIDTH)
    for t in prompt:
        commit(fabric, int(t), "simultaneous")
    hist = list(prompt)
    steps = []
    for step in range(STEPS):
        s = ladder.serve(hist[-8:])
        if not s.candidates:
            sink(dict(t=len(hist), halt="empty serve")); break
        top = s.candidates[0][1]
        ties = [c for c in s.candidates if c[1] == top]
        capped = len(ties) > TIE_CAP
        ties = ties[:TIE_CAP]
        depth = arm_depth(s.arm)
        cur = fabric.snapshot()
        inter = [interact_candidate(cur, tok, cnt, depth, WIDTH, TEMPORAL_BASE)
                 for tok, cnt in ties]
        win = resolve(inter)
        y = win.token_id
        phys_decided = (len(ties) > 1 and y != ties[0][0])
        cm = commit(fabric, y, win.best_schedule)
        hist.append(y)
        rec = dict(t=len(hist) - 1, y=y, arm=s.arm, keys_tried=s.keys_tried,
                   n_cands=len(s.candidates), tie=len(ties),
                   tie_capped=capped, phys_decided=phys_decided,
                   schedule=win.best_schedule,
                   activity=win.activity_proxy, **cm)
        steps.append(rec)
        sink(rec)
    return hist[len(prompt):], steps


def loop_period(gen, pmax=96):
    n = len(gen)
    for p in range(1, min(pmax, n // 3) + 1):
        tail = gen[n - 3 * p:]
        if all(tail[i] == tail[i + p] for i in range(2 * p)):
            return p
    return 0


def onset_of(prompt, gen):
    ctx = list(prompt)
    seen = set(tuple(ctx[i - 8:i]) for i in range(8, len(ctx) + 1))
    for j, y in enumerate(gen):
        ctx.append(y)
        w = tuple(ctx[-8:])
        if w in seen:
            return j
        seen.add(w)
    return None


if __name__ == "__main__":
    n_prompts = int(sys.argv[1]) if len(sys.argv) > 1 else 100
    mm = np.memmap(CORPUS, dtype=np.uint16, mode="r")
    assert N_TRAIN < PROMPT_AT, "holdout violated"
    train = [int(x) for x in mm[:N_TRAIN]]
    t0 = time.time()
    ladder = BackoffLadderMemory(max_order=8, exact_floor=3,
                                 mixed=False, vocab=50257)
    for i in range(len(train)):
        ladder.observe_step(train[max(0, i - 8):i], train[i])
    build_s = round(time.time() - t0, 1)
    ta = np.asarray(train, dtype=np.uint16)
    tw = np.lib.stride_tricks.sliding_window_view(ta, 8)
    train8 = np.sort(np.ascontiguousarray(tw).view(
        np.dtype((np.void, 16))).ravel())
    print(f"ladder built: {build_s}s, {len(ladder.tables):,} keys", flush=True)

    tracef = gzip.open(os.path.join(OUT, "free_run_m2.ndjson.gz"), "wt")
    runs = []
    t0 = time.time()
    for p in range(n_prompts):
        a = PROMPT_AT + p * (PROMPT_LEN * 4)
        prompt = [int(x) for x in mm[a:a + PROMPT_LEN]]
        tracef.write(json.dumps({"run": p, "prompt": prompt}) + "\n")
        gen, steps = run_one(prompt, ladder,
                             lambda d: tracef.write(json.dumps(
                                 {"run": p, **d},
                                 separators=(",", ":")) + "\n"))
        g = np.asarray(gen, dtype=np.uint16)
        if len(g) >= 8:
            win = np.lib.stride_tricks.sliding_window_view(g, 8)
            keys = np.ascontiguousarray(win).view(
                np.dtype((np.void, 16))).ravel()
            idx = np.clip(np.searchsorted(train8, keys), 0, len(train8) - 1)
            nov_train = 1.0 - float((train8[idx] == keys).mean())
        else:
            nov_train = 1.0
        pw = set(tuple(prompt[i:i + 8]) for i in range(len(prompt) - 7))
        ctx = list(prompt)
        fp = []
        for y in gen:
            ctx.append(y)
            fp.append(tuple(ctx[-8:]) in pw)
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

    # determinism: replay 5 prompts (fresh fabric each; ladder frozen)
    replay_ok = True
    for p in range(min(5, n_prompts)):
        a = PROMPT_AT + p * (PROMPT_LEN * 4)
        prompt = [int(x) for x in mm[a:a + PROMPT_LEN]]
        g1, _ = run_one(prompt, ladder, lambda d: None)
        g2, _ = run_one(prompt, ladder, lambda d: None)
        replay_ok &= (g1 == g2)

    loops = [r for r in runs if r["loop_period"] > 0]
    onsets = sorted(r["onset"] for r in runs if r["onset"] is not None)
    arm_tot = {}
    for r in runs:
        for k, v in r["arms"].items():
            arm_tot[k] = arm_tot.get(k, 0) + v
    summary = dict(
        basis="suite: BackoffLadderMemory (frozen, no live tier) + "
              "interact/resolve with physical-activity tie-break + fabric "
              "commit under best schedule",
        deviations="train=1M (not 2M), mixed=False — RAM law measured: "
                   "ladder dicts 5,700 B/token mixed / 3,300 exact-only "
                   "vs FM pack 7.31 B/token; see docstring",
        prompts=n_prompts, steps=STEPS, train_tokens=N_TRAIN,
        build_s=build_s, ladder_keys=len(ladder.tables),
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
        replay_exact_5=bool(replay_ok),
        seconds=round(time.time() - t0, 1),
        runs=runs)
    json.dump(summary, open(os.path.join(OUT, "free_run_m2.json"), "w"),
              indent=1)
    print(json.dumps({k: v for k, v in summary.items() if k != "runs"},
                     indent=1))
