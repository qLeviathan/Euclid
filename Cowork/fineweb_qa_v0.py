"""fineweb_qa_v0 — the Q&A harness on real FineWeb, three-path protocol.

Questions are CLOZE items drawn from HELD-OUT text (beyond every training
boundary): a sentence with its final content token removed is the question;
the removed token is the answer. Paths:

  longterm  — the euclid ladder over trained memory only
  +overlay  — the same, with the question indexed as live context
  top-8     — retrieval recall: was the answer in the candidate set at all

A second section plants DOCUMENT needles in real text: an early sentence's
continuation queried after thousands of intervening real tokens.

Every item reports: the decoded question, the gold answer, each path's
answer, the serving order, candidate count, and tie-class size. Aggregates
at two memory scales. Replay is implicit (the ladder is deterministic).
"""
import json, os, sys, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "Anthropic"))
from euclid.corpus.store import BitsCorpus
from euclid.experiments.fineweb_ingest import ingest
from euclid.memory.retrieve import retrieve
from euclid.generation.model import seed_state, build_overlay
from euclid.algebra.zeckendorf import encode_value
from euclid.corpus import tokenizer as tok

RES = os.path.join(HERE, "..", "Anthropic", "euclid", "results")
if not os.path.exists(os.path.join(RES, "slice40m.bits")):
    RES = "/tmp/mw/euclid/results"
corp = BitsCorpus(os.path.join(RES, "slice40m.bits"), os.path.join(RES, "manifest_head.jsonl"))

def ladder_answer(M, q_ids, overlay=None):
    st = seed_state(list(q_ids))
    r = retrieve(st, M, overlay)
    c = r["candidates"]
    if not c:
        return None, r["order"], 0, 0, []
    cmax = max(c.values())
    pool = sorted(t for t, v in c.items() if v == cmax)
    pred = pool[0]
    top8 = sorted(c, key=lambda t: (-c[t], t))[:8]
    return pred, r["order"], len(c), len(pool), top8

def make_cloze(ids, n_items, start, min_len=6, max_len=18):
    DOT = tok.encode(".")[0]
    items = []
    i = start
    while len(items) < n_items and i < len(ids) - 40:
        if ids[i] == DOT:
            j = i + 1; k = j
            while k < j + max_len and k < len(ids) and ids[k] != DOT:
                k += 1
            if min_len <= k - j <= max_len and ids[k] == DOT:
                sent = [int(x) for x in ids[j:k]]
                txt = tok.decode(sent)
                if txt.count("\n") == 0 and sum(ch.isalpha() or ch.isspace() for ch in txt) > 0.8 * len(txt):
                    items.append((sent[:-1], sent[-1]))
            i = k
        else:
            i += 1
    return items

def run_cloze(M, items, use_overlay):
    hits = t8 = served = ties = 0
    ex = []
    for q, gold in items:
        ov = build_overlay(list(q), M.K) if use_overlay else None
        pred, order, ncand, tie, top8 = ladder_answer(M, q, ov)
        if pred is not None:
            served += 1
            ties += tie > 1
            if pred == gold: hits += 1
            if gold in top8: t8 += 1
        if len(ex) < 8:
            ex.append(dict(q=tok.decode(q), gold=tok.decode([gold]),
                           pred=tok.decode([pred]) if pred is not None else None,
                           order=order, candidates=ncand, tie_class=tie,
                           correct=pred == gold,
                           top8=[tok.decode([t]) for t in top8[:5]]))
    n = len(items)
    return dict(n=n, top1=hits, top1_pct=round(100 * hits / n, 1),
                top8=t8, top8_pct=round(100 * t8 / n, 1),
                served=served, tie_rate_pct=round(100 * ties / max(1, served), 1)), ex

def run_needles(M, n_items=6, gap=4000):
    """Real-document needles: question = first tokens of an early sentence,
    asked after `gap` real tokens; answer = its actual continuation."""
    out = []
    ids = list(corp.tokens(17_200_000, gap + 4000))
    DOT = tok.encode(".")[0]
    i = 0
    while len(out) < n_items and i < 2000:
        if ids[i] == DOT and ids[i + 1] != DOT:
            head = ids[i + 1:i + 5]
            gold = ids[i + 5]
            prompt = ids[i + 1:i + 1 + 60] + ids[i + 60:i + 60 + gap] + head
            ov = build_overlay(list(prompt), M.K)
            pred, order, ncand, tie, top8 = ladder_answer(M, prompt, ov)
            out.append(dict(head=tok.decode(head), gold=tok.decode([gold]),
                            pred=tok.decode([pred]) if pred is not None else None,
                            correct=pred == gold, gap=gap, order=order))
            i += 400
        i += 1
    hits = sum(1 for r in out if r["correct"])
    return dict(n=len(out), correct=hits), out

if __name__ == "__main__":
    N = int(sys.argv[1]) if len(sys.argv) > 1 else 1_000_000
    M, st = ingest(N, 8)
    held = np.array(list(corp.tokens(17_000_000, 400_000)), dtype=np.int64)
    items = make_cloze(held, 300, 0)
    print(f"memory {st['tokens']:,} tokens | cloze items {len(items)}")
    agg_lt, ex_lt = run_cloze(M, items, use_overlay=False)
    agg_ov, ex_ov = run_cloze(M, items, use_overlay=True)
    ndl, ndl_ex = run_needles(M)
    print("longterm :", json.dumps(agg_lt))
    print("+overlay :", json.dumps(agg_ov))
    print("needles  :", json.dumps(ndl))
    for e in ex_lt[:5]:
        print(f"  Q: ...{e['q'][-46:]!r} | gold {e['gold']!r} | pred {e['pred']!r} "
              f"[k={e['order']} c={e['candidates']} tie={e['tie_class']}] "
              f"{'CORRECT' if e['correct'] else 'wrong'}")
    os.makedirs(os.path.join(HERE, "results"), exist_ok=True)
    json.dump(dict(memory_tokens=st["tokens"], items=len(items),
                   longterm=agg_lt, overlay=agg_ov, needles=ndl,
                   examples=ex_lt, examples_overlay=ex_ov, needle_examples=ndl_ex),
              open(os.path.join(HERE, "results", f"fineweb_qa_{N}.json"), "w"), indent=1)
