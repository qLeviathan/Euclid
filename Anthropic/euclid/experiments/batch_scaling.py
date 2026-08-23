"""Book XXI, extended: the batch scaling harness on the dual-rail fabric.

Two sweeps:
  FABRIC — B parallel dual-rail lanes fed real corpus tokens: pure
           deterministic carry/split throughput, with the three exact gates
           (F-rail, L-rail with boundary counters, focus witness) enforced
           at every checkpoint. A gate failure exits nonzero.
  WALKS  — B independent generation walks (TensorMemory, ladder law),
           each committing into its own dual-rail register lane.
"""
import json, os, sys, time
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from euclid.corpus.store import BitsCorpus
from euclid.tensor.dualrail import DualRailBatch
from euclid.tensor.memory import TensorMemory
from euclid.tensor.fold import fold_windows
from euclid.algebra.zeckendorf import encode_value
from euclid.algebra.fibonacci import F, L

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "..", "results")

VOC = 50257
MASK = np.zeros(VOC, dtype=np.uint64)
FV = np.zeros(VOC, dtype=np.int64)
LV = np.zeros(VOC, dtype=np.int64)
for t in range(VOC):
    sh = encode_value(t + 1)
    m = 0
    for k in sh:
        m |= 1 << (k - 2)
    MASK[t] = m
    FV[t] = sum(F(k) for k in sh)
    LV[t] = sum(L(k) for k in sh)

def fabric_sweep(ids, batches, steps=512):
    rows = []
    for B in batches:
        need = B * steps
        toks = ids[:need].reshape(steps, B)
        dr = DualRailBatch(B)
        t0 = time.time()
        for r in range(steps):
            row = toks[r].astype(np.int64)
            dr.deposit(MASK[row], FV[row], LV[row])
        dt = time.time() - t0
        g = dr.gates()
        if not g["all"]:
            print("GATE FAILURE", g); sys.exit(1)
        rows.append(dict(B=B, steps=steps, deposits=need,
                         tok_per_s=int(need / dt), sec=round(dt, 2),
                         carries_per_tok=round(float(dr.carries.sum()) / need, 3),
                         splits_per_tok=round(float(dr.splits.sum()) / need, 3),
                         boundary_b0=int(dr.b0.sum()), boundary_b1=int(dr.b1.sum()),
                         gates=g))
        print(json.dumps(rows[-1]))
    return rows

def walk_sweep(ids, tm, batches, steps=64, K=3):
    rows = []
    for B in batches:
        rng = np.random.default_rng(9)
        starts = rng.integers(100, 900_000, size=B)
        hist = [[int(ids[s]), int(ids[s + 1])] for s in starts]
        dr = DualRailBatch(B)
        emitted = 0
        t0 = time.time()
        for _ in range(steps):
            picks = np.zeros(B, dtype=np.int64)
            for i in range(B):                        # lookup per lane (sorted arrays)
                pred = 0
                for k in range(K, 0, -1):
                    w = np.array(hist[i][-k:], dtype=np.int64)
                    lo, hi, _ = fold_windows(w, k)
                    r = tm.lookup(k, lo[-1], hi[-1])
                    if r is None:
                        continue
                    nxt, cnt = r
                    order = np.lexsort((nxt, -cnt))
                    pred = int(nxt[order[0]])
                    break
                picks[i] = pred
                hist[i].append(pred)
            dr.deposit(MASK[picks], FV[picks], LV[picks])   # commit: one batched cascade
            emitted += B
        dt = time.time() - t0
        g = dr.gates()
        if not g["all"]:
            print("GATE FAILURE", g); sys.exit(1)
        rows.append(dict(B=B, steps=steps, emitted=emitted,
                         walks_tok_per_s=int(emitted / dt), sec=round(dt, 2),
                         gates_all=g["all"]))
        print(json.dumps(rows[-1]))
    return rows

if __name__ == "__main__":
    corp = BitsCorpus(os.path.join(RES, "slice40m.bits"),
                      os.path.join(RES, "manifest_head.jsonl"))
    ids = np.array(list(corp.tokens(0, corp.n_tokens)), dtype=np.int64)
    print(f"corpus {len(ids):,} tokens")
    print("=== FABRIC sweep (pure carry/split, gates every batch) ===")
    fab = fabric_sweep(ids, (16, 256, 1024, 4096, 16384))
    print("=== building TensorMemory K=3 on the full slice ===")
    t0 = time.time()
    tm = TensorMemory(K=3).build(ids)
    print(f"built in {time.time()-t0:.1f}s")
    print("=== WALK sweep (B parallel generations, dual-rail commits) ===")
    wk = walk_sweep(ids, tm, (16, 128, 1024))
    json.dump(dict(corpus=int(len(ids)), fabric=fab, walks=wk),
              open(os.path.join(RES, "batch_scaling.json"), "w"), indent=1)
