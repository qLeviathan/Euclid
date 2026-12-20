"""free_run_1m_baseline — the euclid-basis control paired with M-2S.

PURPOSE. M-2S (suite-basis closed loop) runs at 1M train because the
ladder's dict tables cost ~3,300 B/token exact-only (measured 5,700 with
mixed arms) and 2M does not fit the container. A paired comparison demands
the euclid basis at the SAME train size and prompts; the frozen 2M M-2
remains the architecture baseline of record. Everything here is
free_run_v0's machinery unchanged — only N_TRAIN, prompt count, and the
output directory differ.
"""
import gzip, json, os, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import free_run_v0 as fr

N_TRAIN = 1_000_000
N_PROMPTS = 100
OUT = os.path.join(HERE, "results", "free_run_1m")
os.makedirs(OUT, exist_ok=True)

if __name__ == "__main__":
    mm = np.memmap(fr.CORPUS, dtype=np.uint16, mode="r")
    from euclid.bench import guard_holdout
    guard_holdout(N_TRAIN, fr.PROMPT_AT, 0)
    train = [int(x) for x in mm[:N_TRAIN]]
    t0 = time.time()
    M = fr.Memory(K=fr.K).observe(train)
    pid, tabs, pcodes = fr.build_pool_memory(train, 50257)
    ta = np.asarray(train, dtype=np.uint16)
    tw = np.lib.stride_tricks.sliding_window_view(ta, 8)
    train8 = np.sort(np.ascontiguousarray(tw).view(
        np.dtype((np.void, 16))).ravel())
    build_s = round(time.time() - t0, 1)

    tracef = gzip.open(os.path.join(OUT, "trace.ndjson.gz"), "wt")
    runs = []
    t0 = time.time()
    for p in range(N_PROMPTS):
        a = fr.PROMPT_AT + p * (fr.PROMPT_LEN * 4)
        prompt = [int(x) for x in mm[a:a + fr.PROMPT_LEN]]
        tracef.write(json.dumps({"run": p, "prompt": prompt}) + "\n")
        gen, arms = fr.run_one(prompt, M, pid, tabs, pcodes,
                               lambda d: tracef.write(json.dumps(
                                   {"run": p, **d},
                                   separators=(",", ":")) + "\n"))
        nov, longest = fr.novelty(gen, train8)
        runs.append(dict(p=p, emitted=len(gen), arms=arms,
                         novel8=round(nov, 4), longest_verbatim=longest,
                         loop_period=fr.loop_period(gen),
                         distinct_ratio=round(len(set(gen))
                                              / max(1, len(gen)), 3)))
    tracef.close()
    em = [r["emitted"] for r in runs]
    summary = dict(
        basis="euclid free_run_v0 (live-overlay-first arbitration)",
        prompts=N_PROMPTS, steps_requested=fr.STEPS, train_tokens=N_TRAIN,
        build_s=build_s,
        full_length_rate=round(sum(1 for e in em if e == fr.STEPS)
                               / len(em), 4),
        arms_total={k: int(sum(r["arms"][k] for r in runs))
                    for k in ("live", "longterm", "pool")},
        novel8_mean=round(float(np.mean([r["novel8"] for r in runs])), 4),
        distinct_ratio_mean=round(float(np.mean(
            [r["distinct_ratio"] for r in runs])), 3),
        looping_runs=sum(1 for r in runs if r["loop_period"] > 0),
        loop_period_median=(int(np.median(
            [r["loop_period"] for r in runs if r["loop_period"] > 0]))
            if any(r["loop_period"] > 0 for r in runs) else None),
        seconds=round(time.time() - t0, 1),
        runs=runs)
    json.dump(summary, open(os.path.join(OUT, "summary.json"), "w"),
              indent=1)
    print(json.dumps({k: v for k, v in summary.items() if k != "runs"},
                     indent=1))
