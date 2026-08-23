"""cross_validate — read the caslo-live ledger ALONE and recover the words.

For every generation step: the INJECT shell set must equal zeck(tid+1) of the
COMMIT token (algebra check), and the COMMIT tokens concatenated must decode to
the generated text (language check). No euclid state is consulted.

Run (Euclid repo root):
    PYTHONPATH=OpenAI/caslo-live-suite/caslo-live-suite/src:Anthropic \
        python3 bridge/cross_validate.py [ledger.ndjson]
"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "Anthropic"))
from euclid.algebra.zeckendorf import encode_value
from euclid.corpus import tokenizer as tok
from caslo_live.audit import verify_audit

led = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "results", "generation_audit.ndjson")
ok, n, err = verify_audit(led)
print(f"chain: {'VALID' if ok else 'BROKEN'} over {n} records{' err=' + str(err) if err else ''}")
steps = {}
for line in open(led):
    e = json.loads(line)["event"]
    s = steps.setdefault(e["event_id"], dict(inject=[], carry=0, split=0, commit=None))
    if e["rule"] == "INJECT":   s["inject"].append(e["position"])
    elif e["rule"] == "CARRY":  s["carry"] += 1
    elif e["rule"] == "SPLIT":  s["split"] += 1
    elif e["rule"] == "COMMIT": s["commit"] = e["position"]
rows = []; text = []; match = 0
for sid in sorted(steps):
    s = steps[sid]
    if s["commit"] is None:
        continue
    tid = s["commit"]
    good = sorted(s["inject"]) == encode_value(tid + 1)
    match += good
    w = tok.decode([tid]); text.append(w)
    rows.append(dict(step=sid, shells=sorted(s["inject"]), carries=s["carry"],
                     splits=s["split"], tid=tid, word=w, shells_match=good))
    print(f"{sid:>4} shells={str(sorted(s['inject'])):24s} R1={s['carry']:<3} R3={s['split']:<3} "
          f"tid={tid:<6} {'MATCH' if good else 'MISMATCH':8s} {w!r}")
sent = "".join(text)
print(f"\nshell cross-check: {match}/{len(rows)} MATCH")
print(f"reconstructed from the ledger alone:\n{sent!r}")
json.dump(dict(chain_valid=ok, records=n, shells_match=f"{match}/{len(rows)}",
               steps=rows, reconstructed_text=sent),
          open(os.path.join(HERE, "results", "cross_validation.json"), "w"), indent=1)
