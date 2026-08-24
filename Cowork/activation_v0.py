"""activation_v0 — does the work per answer stay bounded as memory grows?

DEFINITIONS.
  N          training tokens spined (1M, 4M, 16M — nested prefixes)
  stored     occurrence nodes held: documents + paragraphs + sentences + words
  touched    nodes visited answering one query: one posting lookup, the
             posting's documents, sig-admitted paragraphs and sentences,
             plus exact verification against the one token array
  rho        touched / stored — the activation density
  query      an exact 6-token span drawn from a sentence inside the spine
             (20 queries per rung, fixed positions, every one verifiable)

THE HYPOTHESIS UNDER TEST (the hierarchy's whole justification): as N grows
10x, `touched` should grow far slower than `stored` — long-context memory as
addressability, not as keeping every token computationally active.
"""
import json, os, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
for cand in (os.path.join(HERE, "..", "Anthropic"), "/tmp/mw", os.path.join(HERE, "..")):
    if os.path.isdir(os.path.join(cand, "euclid")):
        ROOT = cand; sys.path.insert(0, cand); break
from euclid.structure.spine import Spine
from euclid.corpus.store import BitsCorpus
from euclid.corpus import tokenizer as tok
from euclid.bench import load, rss_mb

RES = os.path.join(ROOT, "euclid", "results")
OUT = os.path.join(HERE, "results"); os.makedirs(OUT, exist_ok=True)

if __name__ == "__main__":
    corp = BitsCorpus(os.path.join(RES, "slice40m.bits"),
                      os.path.join(RES, "manifest_head.jsonl"))
    rows = []
    for N in (1_000_000, 4_000_000, 16_000_000):
        sp = Spine(tok.decode)
        got = 0
        t0 = time.time()
        for doc_id, ids in corp.documents():
            if got + len(ids) > N:
                break
            if len(ids) > 8:
                sp.add_document(ids)
                got += len(ids)
        build_s = time.time() - t0
        st = sp.stored()
        stored = st["docs"] + st["paragraphs"] + st["sentences"] + st["words"]
        ok, why = sp.verify_primitives()
        assert ok, why
        # token document-frequency, for the rare-fact family
        df = {t: len(v) for t, v in sp.posting.items()}
        rng = np.random.default_rng(23)
        touched_all, touched_v0, found = [], [], 0
        touched_rare, found_rare, occs_all = [], 0, []
        for qi in range(20):
            d = int(rng.integers(0, len(sp.doc_rows)))
            row = sp.doc_rows[d]
            sent = row["sents"][int(rng.integers(0, len(row["sents"])))]
            a = sent[0]
            q = sp.tokens[a:a + 6]
            if len(q) < 6:
                continue
            hits0, t0n = sp.locate(q, route="v0")
            hits, touched = sp.locate(q, route="v1")
            touched_v0.append(t0n)
            touched_all.append(touched)
            occs_all.append(len(hits))
            found += bool(hits)
        # family B — a SPECIFIC distant fact: 6-gram anchored on a token
        # whose document frequency is at most 3, answered with early exit
        for qi in range(20):
            for _ in range(200):
                d = int(rng.integers(0, len(sp.doc_rows)))
                row = sp.doc_rows[d]
                toks = sp.tokens[row["start"]:row["end"]]
                rare_pos = [i for i, t in enumerate(toks)
                            if df.get(t, 0) <= 3 and 3 <= i < len(toks) - 3]
                if rare_pos:
                    i = rare_pos[int(rng.integers(0, len(rare_pos)))]
                    q = toks[i - 3:i + 3]
                    break
            else:
                continue
            hits, touched = sp.locate(q, route="v1", early_stop=True)
            touched_rare.append(touched)
            found_rare += bool(hits)
        mem = sp.memory_equation()
        rows.append(dict(
            N=got, build_s=round(build_s, 1), rss_mb=rss_mb(),
            stored=stored, states=st["states_interned"],
            intern_hits=st["intern_hits"],
            reuse=round(st["intern_hits"] / max(1, st["intern_hits"]
                        + st["states_interned"]), 3),
            found=f"{found}/{len(touched_all)}",
            touched_mean=int(np.mean(touched_all)),
            touched_p90=int(np.percentile(touched_all, 90)),
            touched_v0_mean=int(np.mean(touched_v0)),
            occurrences_mean=round(float(np.mean(occs_all)), 1),
            rare=dict(n=len(touched_rare),
                      found=found_rare,
                      touched_mean=int(np.mean(touched_rare)) if touched_rare else None,
                      touched_p90=int(np.percentile(touched_rare, 90)) if touched_rare else None,
                      rho=round(float(np.mean(touched_rare)) / stored, 7) if touched_rare else None),
            rho=round(float(np.mean(touched_all)) / stored, 5),
            flat_scan_equivalent=got,
            memory=mem))
        r = rows[-1]
        print(f"N={r['N']:>10,} stored={r['stored']:>9,} states={r['states']:>9,} "
              f"reuse={r['reuse']:.3f} touched={r['touched_mean']:>6,} "
              f"rho={r['rho']:.5f} found={r['found']}", flush=True)
    a, b = rows[0], rows[-1]
    verdict = dict(
        stored_growth=round(b["stored"] / a["stored"], 1),
        find_all_growth=round(b["touched_mean"] / max(1, a["touched_mean"]), 1),
        occurrence_growth=round(b["occurrences_mean"] / max(0.1, a["occurrences_mean"]), 1),
        find_all_note=("find-ALL of a common span is bounded below by its true "
                       "occurrence count, which itself grows with the corpus — "
                       "growth here is the task, not the route"),
        rare_touched_growth=round(b["rare"]["touched_mean"]
                                  / max(1, a["rare"]["touched_mean"]), 1),
        rare_rho_falls=bool(b["rare"]["rho"] < a["rare"]["rho"]),
        statement=("reaching a SPECIFIC distant fact: touched went {} -> {} "
                   "while stored grew {}x — activation density {} -> {}"
                   .format(a["rare"]["touched_mean"], b["rare"]["touched_mean"],
                           round(b["stored"] / a["stored"], 1),
                           a["rare"]["rho"], b["rare"]["rho"])))
    json.dump(dict(rows=rows, verdict=verdict),
              open(os.path.join(OUT, "activation.json"), "w"), indent=1)
    print(json.dumps(verdict, indent=1))
