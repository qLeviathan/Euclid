"""Book XX: necessity by removal. Each coordinate/operation is deleted and the
measurable consequence recorded. Held-out = 20k tokens after a 1M train
boundary; needle = ordered recall at gap 8192.
"""
import json, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
from euclid.corpus.store import BitsCorpus
from euclid.memory.store import Memory
from euclid.memory.retrieve import retrieve
from euclid.algebra.state import State
from euclid.algebra.zeckendorf import encode_value
from euclid.algebra.fold import fold_ordered
from euclid.experiments.fineweb_ingest import ingest
from euclid.experiments.generation_eval import light_resolve

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "..", "results")

class SumMemory(Memory):
    """ORDER ABLATED: keys are the SUM of the window (the estate's deployed
    count-cascade key) instead of the fold word."""
    def observe(self, ids):
        K = self.K
        for i in range(len(ids) - 1):
            nxt = ids[i + 1]
            for k in range(1, K + 1):
                if i + 1 - k < 0:
                    break
                key = sum(ids[i + 1 - k:i + 1])
                d = self.tables[k].setdefault(key, {})
                d[nxt] = d.get(nxt, 0) + 1
        self.n_tokens += len(ids); self.n_docs += 1
        return self

def eval_law(M, held, law, keyer="fold"):
    st = State(); [st.commit(t) for t in held[:2]]
    hits = amb = 0
    for i in range(2, len(held) - 1):
        cands = {}
        for k in range(min(M.K, len(st.recent)), 0, -1):
            key = (st.key(k) if keyer == "fold" else sum(st.recent[-k:]))
            d = M.tables[k].get(key) if key is not None else None
            if d:
                cands = d; break
        if cands:
            if law == "full":
                pred, c, D, n = light_resolve(cands, st.top_shell())
                amb += n > 1
            elif law == "no_kernel":
                pred = min(cands, key=lambda t: (-cands[t], t))
            elif law == "no_count":
                d_ctx = st.top_shell()
                pred = min(cands, key=lambda t: (abs(encode_value(t+1)[-1]-d_ctx), t))
            elif law == "det_only":
                pred = next(iter(cands)) if len(cands) == 1 else None
            if pred == held[i]:
                hits += 1
        st.commit(held[i])
    n = len(held) - 3
    return round(100 * hits / n, 2)

if __name__ == "__main__":
    corp = BitsCorpus(os.path.join(RES, "slice40m.bits"),
                      os.path.join(RES, "manifest_head.jsonl"))
    held = list(corp.tokens(1_000_000, 20_000))
    M, _ = ingest(1_000_000, 8)
    rows = []
    rows.append(dict(config="full ladder (order+count+kernel+addr)",
                     top1=eval_law(M, held, "full")))
    rows.append(dict(config="- kernel tie-break", top1=eval_law(M, held, "no_kernel")))
    rows.append(dict(config="- count evidence (kernel only)", top1=eval_law(M, held, "no_count")))
    rows.append(dict(config="- resolution (cancellation law)", top1=eval_law(M, held, "det_only")))
    # order ablation: sum keys at matched scale (smaller N for time)
    N2 = 300_000
    ids = list(corp.tokens(0, N2))
    Mf = Memory(K=4); Ms = SumMemory(K=4)
    # document-wise observe for fold; sum memory sees same stream
    from euclid.corpus.store import BitsCorpus as BC
    Mf.observe(ids); Ms.observe(ids)
    held2 = list(corp.tokens(N2, 10_000))
    f1 = eval_law(Mf, held2, "full", keyer="fold")
    s1 = eval_law(Ms, held2, "full", keyer="sum")
    kf = {k: len(Mf.tables[k]) for k in (1, 2, 3, 4)}
    ks = {k: len(Ms.tables[k]) for k in (1, 2, 3, 4)}
    rows.append(dict(config="- order (sum keys, 300k train)", top1=s1,
                     fold_baseline_at_same_scale=f1,
                     distinct_keys_fold=kf, distinct_keys_sum=ks))
    # overlay ablation: the 8192 ordered needle without the live overlay
    from euclid.generation.model import generate
    S1_, S3_, S4_ = 50101, 50103, 50104
    fill = list(corp.tokens(200_000, 8_192))
    prompt = [S3_, S1_, S4_] + fill + [S3_, S1_]
    with_ov, _ = generate(prompt, Memory(K=8), 1)
    no_ov, _ = generate(prompt, Memory(K=8), 1,
                        overlay=Memory(K=8), grow_overlay=False)
    rows.append(dict(config="- live overlay (needle@8192)",
                     with_overlay=(with_ov == [S4_]),
                     without_overlay=(no_ov == [S4_])))
    json.dump(rows, open(os.path.join(RES, "ablation.json"), "w"), indent=1)
    for r in rows:
        print(json.dumps(r))
