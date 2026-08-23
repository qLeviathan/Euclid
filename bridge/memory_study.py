"""memory_study — watching memories form under fold addressing.

Three views, all real data from the FineWeb slice:
  1. GROWTH   — distinct addresses per order as observation proceeds
  2. A MEMORY — one context's address (the bits), and what lives there
  3. STRENGTH — the same address revisited as the corpus grows
"""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Anthropic"))
from euclid.corpus.store import BitsCorpus
from euclid.memory.store import Memory
from euclid.algebra.fold import fold_ordered
from euclid.corpus import tokenizer as tok

RES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Anthropic", "euclid", "results")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
corp = BitsCorpus(os.path.join(RES, "slice40m.bits"), os.path.join(RES, "manifest_head.jsonl"))

# ---- 1. growth: observe document-by-document, checkpoint the tables ----
M = Memory(K=8)
growth = []
got = 0
CHK = [10_000, 30_000, 100_000, 300_000, 1_000_000]
ck = 0
snapshots = {}
probe_ctx = None
for doc_id, ids in corp.documents():
    if len(ids) > 1:
        M.observe(ids)
    got += len(ids)
    if probe_ctx is None and got > 5_000:
        # choose a real, common context from the stream: " of the"-like bigram
        for i in range(len(ids) - 2):
            a, b = ids[i], ids[i + 1]
            if M.tables[2].get(fold_ordered([a, b])) and \
               len(M.tables[2][fold_ordered([a, b])]) >= 4:
                probe_ctx = (a, b)
                break
    while ck < len(CHK) and got >= CHK[ck]:
        growth.append(dict(tokens=got,
                           orders={k: len(M.tables[k]) for k in range(1, 9)}))
        if probe_ctx:
            key = fold_ordered(list(probe_ctx))
            d = M.tables[2].get(key, {})
            snapshots[str(CHK[ck])] = sorted(d.items(), key=lambda x: -x[1])[:8]
        ck += 1
    if ck >= len(CHK):
        break

# ---- 2. one memory, in full ----
a, b = probe_ctx
key_bits, key_len = fold_ordered([a, b])
d2 = M.tables[2][ (key_bits, key_len) ]
top = sorted(d2.items(), key=lambda x: -x[1])[:10]
# the order-3 refinement: prepend the most common predecessor
preds = {}
for (kb, kl), dd in list(M.tables[3].items())[:0]:
    pass
mem_view = dict(
    context_tokens=[a, b],
    context_text=tok.decode([a, b]),
    address_bits=bin(key_bits)[2:][::-1],          # LSB-first, as the tape holds it
    address_len=key_len,
    continuations=[dict(tid=t, count=c, text=tok.decode([t])) for t, c in top],
    n_continuations=len(d2),
    total_observations=sum(d2.values()),
)
# an order-3 sharpening: same (a,b) after its most common predecessor
best3 = None
for (kb3, kl3), dd in M.tables[3].items():
    pass
# cheaper: scan the stream once for trigrams ending in (a,b)
tri = {}
ids = list(corp.tokens(0, 300_000))
for i in range(len(ids) - 2):
    if ids[i + 1] == a and ids[i + 2] == b:
        tri[ids[i]] = tri.get(ids[i], 0) + 1
if tri:
    p = max(tri, key=tri.get)
    k3 = fold_ordered([p, a, b])
    d3 = M.tables[3].get(k3, {})
    top3 = sorted(d3.items(), key=lambda x: -x[1])[:6]
    mem_view["order3"] = dict(
        context_text=tok.decode([p, a, b]),
        address_len=k3[1],
        continuations=[dict(tid=t, count=c, text=tok.decode([t])) for t, c in top3],
        n_continuations=len(d3))

json.dump(dict(growth=growth, memory=mem_view,
               strength={k: [dict(tid=t, count=c, text=tok.decode([t])) for t, c in v]
                         for k, v in snapshots.items()}),
          open(os.path.join(OUT, "memory_study.json"), "w"), indent=1)
print("growth:", [g["tokens"] for g in growth])
print("probe:", repr(mem_view["context_text"]), "->",
      [(x["text"], x["count"]) for x in mem_view["continuations"][:5]])
if "order3" in mem_view:
    print("order3:", repr(mem_view["order3"]["context_text"]), "->",
          [(x["text"], x["count"]) for x in mem_view["order3"]["continuations"][:3]])
