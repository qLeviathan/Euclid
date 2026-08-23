"""lego_constrained — the two-sided law as an intersection, run live.

    LANGUAGE SIDE: the euclid memory ladder proposes continuations (counts).
    PHYSICAL SIDE: a corpus-attested Fibonacci skeleton demands the next
                   token's index; nearest-index backoff when empty.
    RESOLUTION:    highest count within the demanded brick shape.

Novelty oracle: the full 20.97M-token bigram set. The skeleton comes from a
HELD-OUT sentence, so even the shape was never trained on.
"""
import json, os, sys
import numpy as np
sys.path.insert(0, "/tmp/mw")
from euclid.corpus.store import BitsCorpus
from euclid.experiments.fineweb_ingest import ingest
from euclid.memory.retrieve import retrieve
from euclid.generation.model import seed_state
from euclid.algebra.zeckendorf import encode_value
from euclid.corpus import tokenizer as tok

RES = "/tmp/mw/euclid/results"
corp = BitsCorpus(os.path.join(RES, "slice40m.bits"), os.path.join(RES, "manifest_head.jsonl"))
ids = np.array(list(corp.tokens(0, corp.n_tokens)), dtype=np.uint64)
big = np.unique((ids[:-1] << np.uint64(32)) | ids[1:])

def bigram_in_corpus(a, b):
    v = np.uint64((int(a) << 32) | int(b))
    i = np.searchsorted(big, v)
    return bool(i < len(big) and big[i] == v)

D = np.array([encode_value(t + 1)[-1] for t in range(50257)], dtype=np.int64)
M, st = ingest(1_000_000, 8)
print("memory:", st["tokens"], "tokens")

# held-out sentence -> skeleton
DOT = tok.encode(".")[0]
j = 17_000_500
while ids[j] != DOT: j += 1
j += 1; k = j
while ids[k] != DOT and k < j + 16: k += 1
target = [int(x) for x in ids[j:k + 1]]
sk = [int(D[t]) for t in target]
print("held-out sentence:", repr(tok.decode(target)))
print("its skeleton     :", sk)

def generate_constrained(seed, skeleton, allow_delta=(0, 1, 2)):
    st_ = seed_state(list(seed))
    out, notes = [], []
    for want in skeleton:
        r = retrieve(st_, M)                     # LANGUAGE: proposals + counts
        cands = r["candidates"] or {}
        pick, used_d = None, None
        for dd in allow_delta:                   # PHYSICAL: demanded index
            pool = {t: c for t, c in cands.items() if abs(int(D[t]) - want) == dd}
            if pool:
                pick = min(pool, key=lambda t: (-pool[t], t)); used_d = dd
                break
        if pick is None:                         # skeleton wins: best corpus word of that index
            cls = np.flatnonzero(D == want)
            freqs = np.bincount(ids.astype(np.int64), minlength=50257)[cls]
            pick, used_d = int(cls[np.argmax(freqs)]), "vocab"
        out.append(pick)
        notes.append(dict(want=want, got=int(D[pick]), source=("memory" if pick in cands else "vocab"),
                          order=r["order"], cands=len(cands)))
        st_.commit(pick)
    return out, notes

seed = target[:2]                                # two real tokens as the input
gen, notes = generate_constrained(seed, sk[2:])
novel = sum(0 if bigram_in_corpus(a, b) else 1 for a, b in zip(seed + gen, (seed + gen)[1:]))
from_mem = sum(1 for n in notes if n["source"] == "memory")
print("\nCONSTRAINED GENERATION (memory proposes, skeleton disposes):")
print("  ", repr(tok.decode(seed + gen)))
print(f"   slots filled from memory: {from_mem}/{len(notes)} | novel bigrams: "
      f"{novel}/{len(seed+gen)-1} -> {'sequence NOT in corpus' if novel else 'in corpus'}")
print("   skeleton match:", [n["want"] == n["got"] for n in notes].count(True), "exact of", len(notes))
json.dump(dict(held_out=tok.decode(target), skeleton=sk,
               generated=tok.decode(seed + gen), tokens=seed + gen,
               from_memory=from_mem, slots=len(notes),
               novel_bigrams=novel, notes=notes),
          open("/tmp/mw/lab/results/lego_constrained.json", "w"), indent=1)
