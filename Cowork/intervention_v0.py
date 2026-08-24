"""intervention_v0 — does a distant fact CAUSE the generated answer? (Gate M-1)

THE MILESTONE TEST, first form. Two prompts differ in ONE token planted far
to the left; everything after it — hundreds of real filler tokens and the
question suffix — is byte-identical:

    " Alice put the red key in box A."  [G real tokens]  " The red key is in box"
    " Alice put the red key in box B."  [same G tokens]   " The red key is in box"

The system generates through its own closed loop: retrieve -> resolve ->
commit -> the emitted token re-enters the state that produces the next one.
No external model, no candidate supplied from outside.

MEASURES
  flip rate      answers A under prompt-A and B under prompt-B, per gap
  tier           which store served the answer (live overlay = the distant
                 fact routed through state; longterm = corpus prior)
  controls       (1) fact absent: the machine should NOT name a box
                 (2) overlay off: longterm alone should NOT flip

A flip that survives the controls demonstrates context-causality: the
distant token, and nothing else, determined the emission.
"""
import json, os, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
for cand in (os.path.join(HERE, "..", "Anthropic"), "/tmp/mw", os.path.join(HERE, "..")):
    if os.path.isdir(os.path.join(cand, "euclid")):
        sys.path.insert(0, cand); break

from euclid.memory.store import Memory
from euclid.memory.retrieve import retrieve
from euclid.generation.model import seed_state, build_overlay
from euclid.corpus import tokenizer as tok
from euclid.bench import load, guard_holdout

CORPUS = "/tmp/mw/corpus/slice800m.bits"
OUT = os.path.join(HERE, "results"); os.makedirs(OUT, exist_ok=True)
N_TRAIN = 2_000_000
GAPS = (128, 512, 2048)
PAIRS = 12
AGENTS = ["Alice", "Marcus", "Elena", "David", "Sofia", "James",
          "Nadia", "Victor", "Grace", "Henry", "Irene", "Oscar"]
OBJECTS = ["red key", "gold coin", "small map", "old letter",
           "silver ring", "glass vial", "iron nail", "blue stone",
           "torn note", "brass bell", "green seed", "black pawn"]

def answer(M, prompt_ids, overlay_on=True, steps=3):
    """The closed loop, exactly as generate_step runs it, kept explicit here
    so the record shows tier and candidates per emission."""
    ov = Memory(8)
    if overlay_on and len(prompt_ids) > 1:
        ov.observe(list(prompt_ids))
    st = seed_state(list(prompt_ids))
    out, tiers = [], []
    for _ in range(steps):
        r = retrieve(st, M, ov if overlay_on else None)
        c = r["candidates"]
        if not c:
            break
        cmax = max(c.values())
        y = min(t for t, v in c.items() if v == cmax)
        out.append(y); tiers.append(r["tier"])
        st = st.commit(y)
    return out, tiers

if __name__ == "__main__":
    mm = np.memmap(CORPUS, dtype=np.uint16, mode="r")
    guard_holdout(N_TRAIN, len(mm), 200_000)
    train = [int(x) for x in mm[:N_TRAIN]]
    M = Memory(K=8).observe(train)
    fill_base = 5_000_000                      # held-out filler, never trained
    rows, agg = [], {}
    for gi, G in enumerate(GAPS):
        flips = both = servedA = servedB = 0
        ctrl_named = ctrl_flip_off = 0
        for i in range(PAIRS):
            agent, obj = AGENTS[i], OBJECTS[i]
            fact = lambda box: tok.encode(
                f" {agent} put the {obj} in box {box}.")
            filler = [int(x) for x in mm[fill_base + (gi * PAIRS + i) * 4096:
                                         fill_base + (gi * PAIRS + i) * 4096 + G]]
            q = tok.encode(f" The {obj} is in box")
            pA = fact("A") + filler + q
            pB = fact("B") + filler + q
            outA, tiersA = answer(M, pA)
            outB, tiersB = answer(M, pB)
            txtA, txtB = tok.decode(outA), tok.decode(outB)
            gotA = txtA.strip().startswith("A")
            gotB = txtB.strip().startswith("B")
            if gotA and gotB:
                flips += 1
            if gotA or gotB:
                both += 1
            servedA += (tiersA[:1] == ["live"])
            servedB += (tiersB[:1] == ["live"])
            # control 1: no fact planted
            outC, _ = answer(M, filler + q)
            c_txt = tok.decode(outC).strip()
            ctrl_named += c_txt.startswith(("A", "B"))
            # control 2: overlay off — longterm alone
            oA, _ = answer(M, pA, overlay_on=False)
            oB, _ = answer(M, pB, overlay_on=False)
            ctrl_flip_off += (tok.decode(oA).strip().startswith("A")
                              and tok.decode(oB).strip().startswith("B"))
            rows.append(dict(gap=G, agent=agent, object=obj,
                             answer_A=txtA[:16], answer_B=txtB[:16],
                             flip=bool(gotA and gotB),
                             tier_A=tiersA[:1], tier_B=tiersB[:1],
                             control_no_fact=c_txt[:16],
                             control_overlay_off_flip=bool(
                                 tok.decode(oA).strip().startswith("A")
                                 and tok.decode(oB).strip().startswith("B"))))
        agg[str(G)] = dict(pairs=PAIRS, flip_rate=round(flips / PAIRS, 3),
                           either_correct=round(both / PAIRS, 3),
                           served_live_A=servedA, served_live_B=servedB,
                           control_named_box=ctrl_named,
                           control_flip_without_overlay=ctrl_flip_off)
        print(f"gap {G:>5}: flip {flips}/{PAIRS}  live-served {servedA}+{servedB}"
              f"  ctrl-named {ctrl_named}  ctrl-flip-no-overlay {ctrl_flip_off}",
              flush=True)
    out = dict(train_tokens=N_TRAIN, gaps=list(GAPS), pairs_per_gap=PAIRS,
               aggregate=agg, rows=rows,
               reading="a flip served from the live tier, absent in both "
                       "controls, is the distant token causing the emission "
                       "through the machine's own state — the M-1 gate")
    json.dump(out, open(os.path.join(OUT, "intervention_v0.json"), "w"), indent=1)
    print("wrote results/intervention_v0.json")
