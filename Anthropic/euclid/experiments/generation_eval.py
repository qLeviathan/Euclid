"""Book XIX: held-out FineWeb continuation, the wall protocol, free-run.

Two laws are compared under IDENTICAL retrieval:
  OLD (the estate's deterministic cancellation): emit only when the serving
      context admits EXACTLY ONE continuation; any ambiguity halts the walk.
  NEW (the resolution ladder): count > kernel > address always resolves.

The wall protocol logs (achieved, requested) — never a bare number.
"""
import json, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from euclid.corpus.store import BitsCorpus
from euclid.memory.store import Memory
from euclid.memory.retrieve import retrieve
from euclid.generation.model import seed_state, generate_step
from euclid.algebra.zeckendorf import encode_value
from euclid.algebra.state import State

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "..", "results")

def light_resolve(cands, d_ctx, use_kernel=False):
    """The ladder on (count[, |D|], tid) without the full interaction trace.
    MUST order identically to generation.resolve — tested in tests/."""
    best = None
    for tid, c in cands.items():
        D = abs(encode_value(tid + 1)[-1] - d_ctx) if use_kernel else 0
        k = (-c, D, tid)
        if best is None or k < best[0]:
            best = (k, tid, c, D)
    return best[1], best[2], best[3], len(cands)

def eval_heldout(M, held, topk=8, law="new"):
    st = State()
    for t in held[:2]:
        st.commit(t)
    hits = top = amb_resolved = served = 0
    order_hist = {}
    t0 = time.time()
    for i in range(2, len(held) - 1):
        r = retrieve(st, M)
        actual = held[i]
        if r["candidates"]:
            served += 1
            order_hist[r["order"]] = order_hist.get(r["order"], 0) + 1
            if law == "old":
                pred = (list(r["candidates"])[0]
                        if len(r["candidates"]) == 1 else None)
            else:
                pred, c, D, n = light_resolve(r["candidates"], st.top_shell())
                if n > 1:
                    amb_resolved += 1
            if pred == actual:
                hits += 1
            if actual in sorted(r["candidates"],
                                key=lambda t: -r["candidates"][t])[:topk]:
                top += 1
        st.commit(actual)
    n = len(held) - 3
    return dict(steps=n, top1=hits, topk=top, served=served,
                top1_pct=round(100 * hits / n, 2), topk_pct=round(100 * top / n, 2),
                ambiguous_resolved=amb_resolved, orders=order_hist,
                sec=round(time.time() - t0, 2))

def wall(M, train_ids, seed_at, requested, law):
    """The recursion-window protocol: seed 2 tokens, feed predictions back,
    count consecutive exact reconstructions. Returns achieved AND requested."""
    seed = train_ids[seed_at:seed_at + 2]
    truth = train_ids[seed_at + 2: seed_at + 2 + requested]
    st = seed_state(seed)
    achieved = 0
    window_open = True
    for i, actual in enumerate(truth):
        r = retrieve(st, M)
        if not r["candidates"]:
            break
        if law == "old":
            if len(r["candidates"]) != 1:
                break                       # cancellation law: ambiguity halts
            pred = next(iter(r["candidates"]))
        else:
            pred, _, _, _ = light_resolve(r["candidates"], st.top_shell())
        if pred == actual and window_open:
            achieved += 1
        else:
            window_open = False
        st.commit(pred)
    return dict(achieved=achieved, requested=requested, law=law, seed_at=seed_at)

def free_run(M, prompt, steps):
    from euclid.generation.model import generate
    out, _ = generate(prompt, M, steps)
    # repetition: fraction of emitted 4-grams already emitted
    seen = set(); rep = 0
    for i in range(len(out) - 3):
        g = tuple(out[i:i+4])
        if g in seen:
            rep += 1
        seen.add(g)
    return dict(emitted=len(out), requested=steps,
                rep4=round(rep / max(1, len(out) - 3), 3))

if __name__ == "__main__":
    from euclid.experiments.fineweb_ingest import ingest
    N = int(sys.argv[1]) if len(sys.argv) > 1 else 1_000_000
    H = int(sys.argv[2]) if len(sys.argv) > 2 else 20_000
    corp = BitsCorpus(os.path.join(RES, "slice40m.bits"),
                      os.path.join(RES, "manifest_head.jsonl"))
    M, st = ingest(N, 8)
    print("ingest:", json.dumps(st))
    train = list(corp.tokens(0, min(N, 200_000)))       # wall seeds live here
    held = list(corp.tokens(N, H))
    out = dict(ingest=st)
    out["heldout_new"] = eval_heldout(M, held, law="new")
    out["heldout_old"] = eval_heldout(M, held, law="old")
    walls = {"old": [], "new": []}
    for law in ("old", "new"):
        for seed_at in (1000, 5000, 20000, 50000, 100000):
            walls[law].append(wall(M, train, seed_at, 1000, law))
    out["walls"] = walls
    out["free_run"] = free_run(M, train[1000:1008], 200)
    json.dump(out, open(os.path.join(RES, f"eval_{N}.json"), "w"), indent=1)
    print(json.dumps({k: v for k, v in out.items() if k != "ingest"}, indent=1))
