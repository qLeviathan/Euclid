"""bridge_live — euclid generation under the caslo-live audit microscope.

The marriage, stated as a contract:

    euclid  (Anthropic tree)   owns the LANGUAGE LAW:
        memory, retrieval, resolution, commit — WHAT happens and WHY.
    caslo-live  (OpenAI tree)  owns the EVIDENCE LAW:
        rule-level events, hash-chained audit, replay verification —
        THAT it happened, tamper-evident, at cascade-rule granularity.

This module makes every euclid generation step emit caslo-live TraceEvents:
INJECT for each shell of the committed token, CARRY for each R1 firing and
SPLIT for each R3 firing inside the register composition, COMMIT with the
canonical register as the event state. The NDJSON chain is then verified with
the OpenAI suite's own verify_audit — neither side trusts the other's word.

Run (repo root of Euclid/):
    PYTHONPATH=OpenAI/caslo-live-suite/caslo-live-suite/src:Anthropic \
        python3 bridge/bridge_live.py --tokens 200000 --steps 40
"""
import argparse, json, os, sys

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tokens", type=int, default=200_000)
    ap.add_argument("--steps", type=int, default=40)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()

    from caslo_live.events import TraceEvent, Rule
    from caslo_live.audit import AuditWriter, verify_audit
    from euclid.experiments.fineweb_ingest import ingest
    from euclid.corpus.store import BitsCorpus
    from euclid.generation.model import seed_state, build_overlay, generate_step
    from euclid.algebra.zeckendorf import (compose_masks, mask_of, encode_value,
                                           shells_of, SHELL_LO)

    HERE = os.path.dirname(os.path.abspath(__file__))
    res = os.path.join(HERE, "results"); os.makedirs(res, exist_ok=True)
    out = a.out or os.path.join(res, "generation_audit.ndjson")
    open(out, "w").close()          # fresh chain; truncate, never delete

    # euclid side: corpus + memory + state
    eu = os.path.join(HERE, "..", "Anthropic", "euclid", "results")
    if not os.path.exists(os.path.join(eu, "slice40m.bits")):
        eu = os.path.join(os.path.dirname(HERE), "euclid", "results")   # container layout
    corp = BitsCorpus(os.path.join(eu, "slice40m.bits"),
                      os.path.join(eu, "manifest_head.jsonl"))
    M, st = ingest(a.tokens, 8)
    prompt = list(corp.tokens(1_000, 24))
    state = seed_state(prompt)
    overlay = build_overlay(prompt, M.K)

    aw = AuditWriter(out)
    seq = 0; cyc = 0
    counts = {"INJECT": 0, "CARRY": 0, "SPLIT": 0, "COMMIT": 0}
    emitted = []
    for step in range(a.steps):
        sink = []
        reg_before = state.register            # State.commit mutates in place:
        y, state2 = generate_step(state, M, overlay, trace_sink=sink)
        if y is None:                          # capture BEFORE the step.
            break
        # rule-level events for the committed token, re-derived from the
        # SAME algebra the model used (compose with trace)
        tok_mask = mask_of(encode_value(y + 1))
        reg_after, events = compose_masks(reg_before, tok_mask, trace=True)
        for k in shells_of(tok_mask):
            aw.write(TraceEvent(seq=seq, event_id=step, cycle=cyc, rule=Rule.INJECT,
                                position=k, before=(reg_before >> (k - SHELL_LO)) & 1,
                                after=1, frontier_size=len(events)))
            seq += 1; counts["INJECT"] += 1
        for ev in events:
            r = Rule.CARRY if ev["rule"] == "R1" else Rule.SPLIT
            aw.write(TraceEvent(seq=seq, event_id=step, cycle=cyc, rule=r,
                                position=ev["site"], aux_a=ev["span"],
                                aux_b=ev["occupancy"],
                                frontier_size=len(ev["changed"])))
            seq += 1; counts[r.name] += 1
            cyc += 1
        aw.write(TraceEvent(seq=seq, event_id=step, cycle=cyc, rule=Rule.COMMIT,
                            position=y, before=reg_before & 0xFFFFFFFF,
                            after=reg_after & 0xFFFFFFFF,
                            aux_a=sink[0]["order"], aux_b=sink[0]["n_candidates"],
                            state_hash32=reg_after & 0xFFFFFFFF))
        seq += 1; counts["COMMIT"] += 1
        state = state2
        emitted.append(y)
        assert state.register == reg_after          # euclid and the audit agree

    aw.close()
    ok, n, err = verify_audit(out)
    summary = dict(ingested=st, steps=len(emitted), events=seq, rule_counts=counts,
                   chain_valid=ok, chain_records=n, chain_error=err,
                   events_per_token=round(seq / max(1, len(emitted)), 2),
                   audit_path=os.path.relpath(out, HERE))
    json.dump(summary, open(os.path.join(res, "bridge_summary.json"), "w"), indent=1)
    print(json.dumps(summary, indent=1))

if __name__ == "__main__":
    main()
