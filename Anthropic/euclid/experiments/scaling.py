"""Book XXI: the corpus axis, on the hash-free tensor memory.

Held-out top-1/top-8 at orders <=3 as training tokens grow 1M -> 16M, plus
build throughput. This is the experiment the estate never ran past 1.05M."""
import json, os, sys, time
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from euclid.corpus.store import BitsCorpus
from euclid.tensor.memory import TensorMemory
from euclid.tensor.fold import fold_windows
from euclid.algebra.zeckendorf import encode_value

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "..", "results")

D_TOK = None
def d_tok_table(vocab=50257):
    global D_TOK
    if D_TOK is None:
        D_TOK = np.array([encode_value(t + 1)[-1] for t in range(vocab)], dtype=np.int64)
    return D_TOK

def eval_tm(tm, held, K):
    lo = {k: fold_windows(held, k)[0] for k in range(1, K + 1)}
    hi = {k: fold_windows(held, k)[1] for k in range(1, K + 1)}
    top1 = top8 = served = 0
    steps = 0
    for i in range(K, len(held) - 1):
        steps += 1
        actual = int(held[i + 1])
        for k in range(K, 0, -1):
            r = tm.lookup(k, lo[k][i], hi[k][i])
            if r is None:
                continue
            nxt, cnt = r
            served += 1
            order = np.lexsort((nxt, -cnt))
            if int(nxt[order[0]]) == actual:
                top1 += 1
            if actual in set(int(x) for x in nxt[order[:8]]):
                top8 += 1
            break
    return dict(steps=steps, served=served,
                top1_pct=round(100 * top1 / steps, 2),
                top8_pct=round(100 * top8 / steps, 2))

if __name__ == "__main__":
    corp = BitsCorpus(os.path.join(RES, "slice40m.bits"),
                      os.path.join(RES, "manifest_head.jsonl"))
    K = 3
    H = 20000
    held = np.array(list(corp.tokens(corp.n_tokens - H, H)), dtype=np.int64)
    rows = []
    for N in (1_000_000, 4_000_000, 8_000_000, 16_000_000):
        ids = np.array(list(corp.tokens(0, N)), dtype=np.int64)
        t0 = time.time()
        tm = TensorMemory(K=K).build(ids)
        bt = time.time() - t0
        t0 = time.time()
        ev = eval_tm(tm, held, K)
        et = time.time() - t0
        keys = {k: int(len(np.unique(tm.orders[k]["khi"] * np.uint64(2654435761) ^ tm.orders[k]["klo"]))) for k in (1,)}
        row = dict(train_tokens=N, build_s=round(bt, 1),
                   build_tok_per_s=int(N / bt), eval_s=round(et, 1), **ev)
        rows.append(row)
        print(json.dumps(row))
    json.dump(rows, open(os.path.join(RES, "scaling_corpus.json"), "w"), indent=1)
