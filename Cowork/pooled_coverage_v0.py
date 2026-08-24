"""pooled_coverage_v0 — does the delta-from-max-F pool rescue unseen contexts?

THE QUESTION (GD-1, LUT_ALLOCATION_DECISION 2026-07-24). The deployed address
is injective, so a context never learned resolves to nothing and falls to
unigram. The proposed coverage arm coarsens each SYMBOL (prefix of its
delta-from-max-F code) instead of shortening the WINDOW. This harness
measures exactly that trade on real FineWeb:

  baseline ladder   order-k window of exact ids, longest order first
  pooled arm        the same windows with every id replaced by its
                    depth-p pool id — same length, less precision

For every held-out step where the EXACT ladder finds no candidates at
order >= 2 (the fall-to-unigram cases), we ask: does the pooled key at the
same order produce candidates, and is the gold token among them?

Report per depth p: rescue rate, gold-in-rescued rate, candidate count paid.
No reranking hides anything: this is candidate-set arithmetic only.
"""
import json, os, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
for cand in (os.path.join(HERE, "..", "Anthropic"), "/tmp/mw", os.path.join(HERE, "..")):
    if os.path.isdir(os.path.join(cand, "euclid")):
        sys.path.insert(0, cand); break

from euclid.algebra.fibdelta import pool_id
from euclid.memory.store import Memory
from euclid.bench import load, save_rows, guard_holdout

CORPUS = "/tmp/mw/corpus/slice800m.bits"
OUT = os.path.join(HERE, "results"); os.makedirs(OUT, exist_ok=True)
N_TRAIN = 2_000_000
HELD = 20_000
K = 4
DEPTHS = (1, 2, 3)

def fold_key(ids, codes):
    bits = 0; length = 0
    for t in reversed(ids):
        cb, cl = codes[t]
        bits = cb | (bits << cl)
        length += cl
    return (bits, length)

if __name__ == "__main__":
    from euclid.algebra.fold import fibcode
    mm = np.memmap(CORPUS, dtype=np.uint16, mode="r")
    total = len(mm)
    guard_holdout(N_TRAIN, total, HELD)
    train = [int(x) for x in mm[:N_TRAIN]]
    held = [int(x) for x in mm[total - HELD:]]
    vocab = max(max(train), max(held)) + 1

    # pool id per token per depth, precomputed once over the vocabulary
    pid = {p: [pool_id(t + 1, p) for t in range(vocab)] for p in DEPTHS}
    pool_vocab = {p: len(set(pid[p])) for p in DEPTHS}

    # exact memory (the record) and pooled memories (one per depth)
    t0 = time.time()
    M = Memory(K=K).observe(train)
    P = {}
    for p in DEPTHS:
        stream = [pid[p][t] for t in train]
        pm = Memory(K=K)
        # pooled KEY, exact CONTINUATION: observe with pooled context but
        # real next tokens — done by a custom pass
        tabs = pm.tables
        codes = {}
        for i in range(len(stream) - 1):
            nxt = train[i + 1]
            bits = 0; length = 0
            for k in range(1, K + 1):
                j = i + 1 - k
                if j < 0:
                    break
                c = codes.get(stream[j])
                if c is None:
                    c = fibcode(stream[j]); codes[stream[j]] = c
                bits = c[0] | (bits << c[1]); length += c[1]
                d = tabs[k].setdefault((bits, length), {})
                d[nxt] = d.get(nxt, 0) + 1
        P[p] = pm
    build_s = time.time() - t0

    fc = [fibcode(t) for t in range(vocab)]
    fcp = {p: {} for p in DEPTHS}
    steps = miss2 = 0
    rescued = {p: 0 for p in DEPTHS}
    gold_in = {p: 0 for p in DEPTHS}
    cand_paid = {p: [] for p in DEPTHS}
    gold_top1 = {p: 0 for p in DEPTHS}
    for i in range(K, len(held) - 1):
        steps += 1
        gold = held[i + 1]
        ctx = held[i - K + 1:i + 1]
        # exact ladder at orders K..2
        hit = False
        for k in range(K, 1, -1):
            key = fold_key(ctx[-k:], fc)
            if M.tables[k].get(key):
                hit = True; break
        if hit:
            continue
        miss2 += 1
        for p in DEPTHS:
            codes = fcp[p]
            pctx = [pid[p][t] for t in ctx]
            got = None
            for k in range(K, 1, -1):
                bits = 0; length = 0
                ok = True
                for t in reversed(pctx[-k:]):
                    c = codes.get(t)
                    if c is None:
                        c = fibcode(t); codes[t] = c
                    bits = c[0] | (bits << c[1]); length += c[1]
                got = P[p].tables[k].get((bits, length))
                if got:
                    break
            if got:
                rescued[p] += 1
                cand_paid[p].append(len(got))
                if gold in got:
                    gold_in[p] += 1
                    ranked = sorted(got.items(), key=lambda kv: (-kv[1], kv[0]))
                    if ranked[0][0] == gold:
                        gold_top1[p] += 1

    out = dict(
        train_tokens=N_TRAIN, held_steps=steps, K=K,
        exact_ladder_misses_at_order2plus=miss2,
        miss_rate=round(miss2 / steps, 4),
        pool_vocab=pool_vocab,
        build_s=round(build_s, 1),
        depths={str(p): dict(
            rescued=rescued[p],
            rescue_rate=round(rescued[p] / max(1, miss2), 4),
            gold_in_rescued=gold_in[p],
            gold_rate_of_missed=round(gold_in[p] / max(1, miss2), 4),
            gold_top1_of_missed=round(gold_top1[p] / max(1, miss2), 4),
            mean_candidates=round(float(np.mean(cand_paid[p])), 1) if cand_paid[p] else 0,
            p90_candidates=float(np.percentile(cand_paid[p], 90)) if cand_paid[p] else 0)
            for p in DEPTHS},
        reading="rescue_rate is how often a fall-to-unigram context finds a "
                "defined continuation under the pooled key; gold_rate is how "
                "often the right answer is in that set. The price is "
                "mean_candidates — precision spent for coverage.")
    json.dump(out, open(os.path.join(OUT, "pooled_coverage.json"), "w"), indent=1)
    print(json.dumps(out, indent=1))
