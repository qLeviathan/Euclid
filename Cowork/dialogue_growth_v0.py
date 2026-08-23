"""dialogue_growth_v0 — back-and-forth testing with the structure watched.

A conversation: turns alternate between corpus-drawn 'user' segments (real
held-out sentences) and model replies (ladder + live overlay). After every
exchange the STRUCTURE is measured, the way the estate watched it before:

  overlay keys per order  — the live memory growing
  register lit shells     — the canonical physical state
  free studs              — degrees of freedom remaining (of 45)
  tape length             — the ordered identity, append-only
  ties / candidates       — how contested resolution is
  ms per generated token  — the cost of the next word

Checkpoints at total context ~2k / 8k / 32k tokens.
"""
import json, os, sys, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "Anthropic"))
from euclid.corpus.store import BitsCorpus
from euclid.experiments.fineweb_ingest import ingest
from euclid.memory.retrieve import retrieve
from euclid.generation.model import seed_state, build_overlay, generate_step
from euclid.corpus import tokenizer as tok

RES = os.path.join(HERE, "..", "Anthropic", "euclid", "results")
if not os.path.exists(os.path.join(RES, "slice40m.bits")):
    RES = "/tmp/mw/euclid/results"
corp = BitsCorpus(os.path.join(RES, "slice40m.bits"), os.path.join(RES, "manifest_head.jsonl"))

def studs_free(mask):
    free = 0
    for i in range(45):
        b = (mask >> i) & 1
        l = (mask >> (i - 1)) & 1 if i > 0 else 0
        r = (mask >> (i + 1)) & 1
        if not b and not l and not r:
            free += 1
    return free

def overlay_keys(ov):
    return {k: len(ov.tables[k]) for k in range(1, ov.K + 1)}

def run_conversation(M, user_stream, targets, reply_len=24):
    st = seed_state([])
    ov = build_overlay([], M.K)
    hist = []
    rows = []
    turn = 0
    ti = 0
    next_t = 0
    t_idx = 0
    while t_idx < len(targets):
        # USER turn: next real segment
        seg = user_stream[ti:ti + 40]; ti += 40
        for t in seg:
            st.commit(int(t))
            hist.append(int(t))
            if len(hist) >= 2:
                from euclid.algebra.fold import fold_ordered
                i = len(hist) - 2
                for k in range(1, M.K + 1):
                    if i + 1 - k < 0: break
                    key = fold_ordered(hist[i + 1 - k:i + 1])
                    d = ov.tables[k].setdefault(key, {})
                    d[hist[-1]] = d.get(hist[-1], 0) + 1
        # MODEL turn
        ties = cands = 0
        t0 = time.time()
        emitted = 0
        for _ in range(reply_len):
            sink = []
            y, st = generate_step(st, M, ov, trace_sink=sink)
            if y is None: break
            emitted += 1
            hist.append(y)
            r = sink[0]
            cands += r["n_candidates"]
            ties += r["resolution"]["tie_class"] > 1 if "resolution" in r else 0
        ms = (time.time() - t0) / max(1, emitted) * 1000
        turn += 1
        n = st.n_tokens
        if n >= targets[t_idx]:
            rows.append(dict(turns=turn, context=n,
                             overlay=overlay_keys(ov),
                             lit=bin(st.register).count("1"),
                             free_studs=studs_free(st.register),
                             tape_bits=st.tape_len,
                             ms_per_tok=round(ms, 2),
                             mean_cands=round(cands / max(1, emitted), 1),
                             tie_pct=round(100 * ties / max(1, emitted), 1)))
            print(json.dumps(rows[-1]))
            t_idx += 1
    return rows

if __name__ == "__main__":
    M, st_ = ingest(1_000_000, 8)
    stream = list(corp.tokens(17_400_000, 40_000))
    rows = run_conversation(M, stream, targets=[512, 2048, 8192, 32768])
    json.dump(rows, open(os.path.join(HERE, "results", "dialogue_growth.json"), "w"), indent=1)
