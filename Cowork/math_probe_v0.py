"""math_probe_v0 — the first Cowork problem-solving eval.

Train text: the R1 identity family "F(a)+F(b)=F(c)." for k = 2..40, HOLDING
OUT k in {17, 23, 31}. Question: "F(17)+F(18)=" — a sentence that appears
nowhere in training.

  memory path — euclid ladder completes from observed text.
  fabric path — deposit shells {17,18} into a dual-rail lane; the cascade
                fires exactly one carry; the settled register IS the answer.
  combined    — surface template from memory, value from fabric.
"""
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Anthropic"))
from euclid.memory.store import Memory
from euclid.generation.model import generate
from euclid.tensor.dualrail import DualRailBatch
from euclid.algebra.fibonacci import F, L
from euclid.corpus import tokenizer as tok

HOLD = {17, 23, 31}
lines = [f"F({k})+F({k+1})=F({k+2})." for k in range(2, 41) if k not in HOLD]
train_text = " ".join(lines)
train_ids = tok.encode(train_text)
M = Memory(K=8).observe(train_ids)

def ngram_novel(ids, n=6):
    """True if no length-n window of ids occurs in the training stream."""
    tr = set(tuple(train_ids[i:i+n]) for i in range(len(train_ids)-n+1))
    return all(tuple(ids[i:i+n]) not in tr for i in range(max(1, len(ids)-n+1)))

def fabric_answer(a, b):
    dr = DualRailBatch(1)
    mask = np.array([ (1 << (a-2)) | (1 << (b-2)) ], dtype=np.uint64)
    dr.deposit(mask, np.array([F(a)+F(b)]), np.array([L(a)+L(b)]))
    g = dr.gates()
    shells = [i+2 for i in range(64) if (int(dr.w[0]) >> i) & 1]
    return shells, int(dr.carries[0]), int(dr.splits[0]), g["all"]

rows = []
for k in sorted(HOLD):
    q = f"F({k})+F({k+1})="
    want = f"F({k+2})."
    q_ids = tok.encode(q)
    # memory path
    out, _ = generate(list(q_ids), M, 8, grow_overlay=False)
    mem_txt = tok.decode(out)
    mem_ok = mem_txt.startswith(want)
    # fabric path: the cascade solves it
    shells, carries, splits, gates = fabric_answer(k, k+1)
    fab_ok = shells == [k+2]
    fab_txt = f"F({shells[0]})." if len(shells) == 1 else str(shells)
    # combined: template from the grammar, value from the fabric
    comb_txt = f"F({shells[0]})."
    comb_ok = comb_txt == want
    full = list(q_ids) + tok.encode(comb_txt)
    rows.append(dict(k=k, question=q, expected=want,
        memory=dict(text=mem_txt[:24], correct=mem_ok),
        fabric=dict(text=fab_txt, correct=fab_ok, carries=carries,
                    splits=splits, gates_exact=gates),
        combined=dict(text=comb_txt, correct=comb_ok,
                      novel_6gram=ngram_novel(full))))
    print(f"k={k}  Q: {q}")
    print(f"   memory  : {mem_txt[:26]!r:30s} {'CORRECT' if mem_ok else 'WRONG'}")
    print(f"   fabric  : {fab_txt!r:30s} {'CORRECT' if fab_ok else 'WRONG'}"
          f"  ({carries} carry, {splits} splits, gates {'EXACT' if gates else 'FAIL'})")
    print(f"   combined: {comb_txt!r:30s} {'CORRECT' if comb_ok else 'WRONG'}"
          f"  novel-6gram: {ngram_novel(full)}")
mem_score = sum(r["memory"]["correct"] for r in rows)
fab_score = sum(r["fabric"]["correct"] for r in rows)
print(f"\nSCORE  memory {mem_score}/{len(rows)}   fabric {fab_score}/{len(rows)}   "
      f"combined {sum(r['combined']['correct'] for r in rows)}/{len(rows)}")
os.makedirs(os.path.join(os.path.dirname(os.path.abspath(__file__)), "results"), exist_ok=True)
json.dump(dict(train_lines=len(lines), train_tokens=len(train_ids), holdout=sorted(HOLD),
               rows=rows, score=dict(memory=mem_score, fabric=fab_score,
               combined=sum(r["combined"]["correct"] for r in rows))),
          open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
               "results", "math_probe_v0.json"), "w"), indent=1)
