"""novelty_decomposition_v0 — one number becomes four, plus a period.

CALIBRATION THIS INSTRUMENT RECORDS. The M-2 headline "98.6% novel 8-grams
against training" does not by itself witness broad exploration of linguistic
state space: a run orbiting a prompt-induced window graph emits recombined
8-grams that never occurred in training while never leaving the prompt's
material. The remedy is to measure novelty against each candidate source
separately and report the orbit period beside them.

DEFINITIONS (each before use; all windows are 8 tokens).
  training novelty   fraction of emitted windows absent from the training
                     span [0, 2,000,000) of the corpus of record
                     (already measured per run in summary.json).
  prompt novelty     fraction of emitted windows absent from the run's own
                     64-token prompt (window set of the prompt alone).
                     LOW prompt novelty = the run is recombining or
                     replaying prompt material.
  state novelty      fraction of emitted windows absent from the run's own
                     earlier context (prompt + emissions before the window's
                     final token). By construction the orbit's windows all
                     repeat, so post-onset state novelty must approach 0 —
                     this is the autopsy's onset, restated as a rate.
  relation novelty   not defined for M-2: the frozen instrument has no typed
                     relation or proof layer. Recorded as absent-by-design so
                     the schema is stable when domain 3 exists.
  orbit period       loop_period from summary.json (smallest p <= 96 with
                     the final 3p emissions p-periodic).

PREDICTION UNDER TEST. If the intervention's reading is right (the orbit
lives in the prompt's window graph), then post-onset prompt novelty is near
zero even while training novelty stays near one. The gap between those two
columns IS the calibration Marc's note demands.

DATA SOURCE. results/free_run/trace.ndjson.gz + summary.json; corpus
/tmp/mw/corpus/slice800m.bits (sha256-anchored nested prefix, gpt2 u16);
training [0, 2,000,000); prompts at 5,000,000 + 256p, length 64.
"""
import gzip, json, os
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
FR = os.path.join(HERE, "results", "free_run")

runs = {}
for line in gzip.open(os.path.join(FR, "trace.ndjson.gz"), "rt"):
    r = json.loads(line)
    if "prompt" in r:
        runs[r["run"]] = dict(prompt=r["prompt"], gen=[])
    elif "y" in r:
        runs[r["run"]]["gen"].append(r["y"])

summary = json.load(open(os.path.join(FR, "summary.json")))
onsets = {}   # from the autopsy definition, recomputed here to split pre/post
per = []
for p, run in sorted(runs.items()):
    prompt, gen = run["prompt"], run["gen"]
    pw = set(tuple(prompt[i:i + 8]) for i in range(len(prompt) - 7))
    ctx = list(prompt)
    seen = set(pw)
    flags_prompt, flags_state = [], []
    onset = None
    for j, y in enumerate(gen):
        ctx.append(y)
        w = tuple(ctx[-8:])
        flags_prompt.append(w in pw)
        flags_state.append(w in seen)
        if w in seen and onset is None:
            onset = j
        seen.add(w)
    n = len(flags_prompt)
    post = slice(onset, None) if onset is not None else slice(n, n)
    row = summary["runs"][p]
    per.append(dict(
        p=p,
        novelty_training=row["novel8"],
        novelty_prompt=round(1.0 - sum(flags_prompt) / n, 4),
        novelty_prompt_post_onset=(
            round(1.0 - sum(flags_prompt[post]) / max(1, len(flags_prompt[post])), 4)
            if onset is not None else None),
        novelty_state=round(1.0 - sum(flags_state) / n, 4),
        novelty_state_post_onset=(
            round(1.0 - sum(flags_state[post]) / max(1, len(flags_state[post])), 4)
            if onset is not None else None),
        novelty_relation=None,
        onset=onset,
        orbit_period=row["loop_period"]))

def col(name, rows=per):
    v = [r[name] for r in rows if r[name] is not None]
    return dict(mean=round(float(np.mean(v)), 4),
                median=round(float(np.median(v)), 4)) if v else None

agg = dict(
    runs=len(per),
    novelty_training=col("novelty_training"),
    novelty_prompt=col("novelty_prompt"),
    novelty_prompt_post_onset=col("novelty_prompt_post_onset"),
    novelty_state=col("novelty_state"),
    novelty_state_post_onset=col("novelty_state_post_onset"),
    novelty_relation="absent-by-design in M-2 (no typed relation/proof layer)",
    orbit_period=col("orbit_period"))

gap = agg["novelty_training"]["mean"] - agg["novelty_prompt"]["mean"]
out = dict(
    data_source=dict(
        corpus="/tmp/mw/corpus/slice800m.bits (nested sha256-anchored prefix "
               "of caslo_bits/store10bt/corpus.bits, gpt2 u16)",
        training_offsets=[0, 2_000_000],
        prompt_offsets="5,000,000 + 256*p, length 64, p = 0..499",
        trace="results/free_run/trace.ndjson.gz"),
    aggregate=agg, per_run=per[:60],
    reading=(
        "Training novelty {tr:.1%} against prompt novelty {pr:.1%}: the gap "
        "of {gap:.1f} points is prompt-sourced recombination, not linguistic "
        "exploration. Post-onset state novelty {st:.1%} restates the "
        "attractor as a rate. The recorded M-2 conclusion is therefore the "
        "narrow one: finite prompt-local deterministic resolver => eventual "
        "attractor — a property of the arbitration layer, not of the "
        "canonical Fibonacci dynamics.").format(
        tr=agg["novelty_training"]["mean"], pr=agg["novelty_prompt"]["mean"],
        gap=100 * gap,
        st=agg["novelty_state_post_onset"]["mean"]))
json.dump(out, open(os.path.join(FR, "novelty_decomposition.json"), "w"),
          indent=1)
print(json.dumps(agg, indent=1))
print(out["reading"])
