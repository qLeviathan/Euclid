"""generation_study — the proven generative path, on real text, three scales.

Same prompt (drawn from the HELD-OUT region so nothing is verbatim recall),
same law (specificity > count > address), three memories:
  A. reference, 1M tokens, K=8
  B. tensor (hash-free), 16M tokens, K=3
  C. reference 1M K=8 + a topical prompt written by hand
Decoded text is shown as-is, repetition and all — the trace explains it.
"""
import json, os, sys, time
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Anthropic"))
from euclid.corpus.store import BitsCorpus
from euclid.experiments.fineweb_ingest import ingest
from euclid.generation.model import generate, seed_state, build_overlay
from euclid.tensor.memory import TensorMemory
from euclid.tensor.fold import fold_windows
from euclid.algebra.state import State
from euclid.corpus import tokenizer as tok

RES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Anthropic", "euclid", "results")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
corp = BitsCorpus(os.path.join(RES, "slice40m.bits"), os.path.join(RES, "manifest_head.jsonl"))

def run_reference(M, prompt, steps):
    sink = []
    t0 = time.time()
    out, _ = generate(prompt, M, steps, trace_sink=sink)
    return dict(emitted=out, text=tok.decode(out), sec=round(time.time() - t0, 2),
                tiers={t: sum(1 for r in sink if r.get("tier") == t)
                       for t in ("live", "longterm")},
                orders={}, trace=[dict(pos=r["pos"], tier=r["tier"], order=r["order"],
                                       cands=r["n_candidates"], tok=r["emitted"],
                                       text=tok.decode([r["emitted"]]))
                                  for r in sink[:18]])

def run_tensor(tm, prompt, steps, K=3):
    """Generation over the hash-free 16M memory: same ladder, sorted-array lookup."""
    hist = list(prompt)
    out = []
    t0 = time.time()
    for _ in range(steps):
        pred = None
        for k in range(K, 0, -1):
            if len(hist) < k:
                continue
            w = np.array(hist[-k:], dtype=np.int64)
            lo, hi, _ = fold_windows(w, k)
            r = tm.lookup(k, lo[-1], hi[-1])
            if r is None:
                continue
            nxt, cnt = r
            order = np.lexsort((nxt, -cnt))
            pred = int(nxt[order[0]])
            break
        if pred is None:
            break
        out.append(pred); hist.append(pred)
    return dict(emitted=out, text=tok.decode(out), sec=round(time.time() - t0, 2))

held_prompt = list(corp.tokens(17_000_000, 16))     # far beyond every training boundary
M1, _ = ingest(1_000_000, 8)
A = run_reference(M1, held_prompt, 60)

ids16 = np.array(list(corp.tokens(0, 16_000_000)), dtype=np.int64)
tm = TensorMemory(K=3).build(ids16)
B = run_tensor(tm, held_prompt, 60)

C_prompt = tok.encode("The brain is")
C = run_reference(M1, C_prompt, 50)
D = run_tensor(tm, tok.encode("The brain is"), 50)

res = dict(prompt_text=tok.decode(held_prompt), prompt_source="held-out @17M",
           A_ref_1M_K8=A, B_tensor_16M_K3=B,
           C_ref_1M_topical=C, D_tensor_16M_topical=D)
json.dump(res, open(os.path.join(OUT, "generation_study.json"), "w"), indent=1)
print("PROMPT:", repr(res["prompt_text"]))
for k in ("A_ref_1M_K8", "B_tensor_16M_K3", "C_ref_1M_topical", "D_tensor_16M_topical"):
    print(f"\n[{k}] ({res[k]['sec']}s)")
    print(" ", repr(res[k]["text"][:220]))
