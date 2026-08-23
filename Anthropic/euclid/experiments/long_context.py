"""Books VIII+IX: distant recall and the cost of context.

Needles are planted in REAL corpus filler at growing distances; the live
overlay indexes them at read time, so recall is O(K) lookups per step
regardless of distance. Three needle types from the Book IX ladder:
identity, ordered pair, repeated-entity disambiguation.
"""
import json, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from euclid.corpus.store import BitsCorpus
from euclid.memory.store import Memory
from euclid.generation.model import generate

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "..", "results")
S1, S2, S3, S4 = 50101, 50102, 50103, 50104     # sentinel ids beyond corpus use

def filler(corp, n, at=200_000):
    return list(corp.tokens(at, n))

def needle_identity(corp, gap):
    f = filler(corp, gap)
    prompt = [S1, S2] + f + [S1]
    return prompt, S2

def needle_ordered(corp, gap):
    """A->B early; B->A would be the wrong reading. Order must survive."""
    f = filler(corp, gap)
    prompt = [S3, S1, S4] + f + [S3, S1]        # context (S3,S1) -> S4
    return prompt, S4

def needle_repeated(corp, gap):
    """The same entity appears twice with different continuations; only the
    ORDERED 2-context disambiguates."""
    f = filler(corp, gap // 2)
    g = filler(corp, gap - gap // 2, at=400_000)
    prompt = [S1, S2] + f + [S2, S1, S3] + g + [S2, S1]   # (S2,S1) -> S3
    return prompt, S3

if __name__ == "__main__":
    corp = BitsCorpus(os.path.join(RES, "slice40m.bits"),
                      os.path.join(RES, "manifest_head.jsonl"))
    M = Memory(K=8)                              # empty long-term: overlay only
    rows = []
    for gap in (2_048, 8_192, 32_768, 131_072):
        for name, mk in (("identity", needle_identity),
                         ("ordered", needle_ordered),
                         ("repeated", needle_repeated)):
            prompt, want = mk(corp, gap)
            t0 = time.time()
            out, _ = generate(prompt, M, 1)
            dt = time.time() - t0
            rows.append(dict(gap=gap, needle=name, want=want,
                             got=out[0] if out else None,
                             ok=bool(out and out[0] == want),
                             prompt_tokens=len(prompt),
                             sec=round(dt, 2)))
            print(json.dumps(rows[-1]))
    # per-step cost vs context length (the Book VIII question)
    cost = []
    for n in (32, 128, 512, 2048, 8192, 32768, 131072):
        p = filler(corp, n)
        t0 = time.time()
        out, _ = generate(p, Memory(K=8), 20)
        cost.append(dict(context=n, steps=len(out),
                         ms_per_step=round(1000 * (time.time() - t0) / max(1, len(out)), 1)))
    json.dump(dict(needles=rows, step_cost=cost),
              open(os.path.join(RES, "long_context.json"), "w"), indent=1)
    print(json.dumps(cost))
