from __future__ import annotations
from caslo_live.canonicalizer import Canonicalizer,state_hash32
from caslo_live.zeckendorf import encode

def replay_generation_trace(records,width: int=2048,temporal_base: int=32,initial_state=None):
    """Replay winner tokens/schedules and require committed state hashes to match."""
    c=Canonicalizer(width); errors=[]
    if initial_state is not None: c.load(initial_state)
    for rec in records:
        w=rec["winner"]; tok=int(w["token_id"]); schedule=w["best_schedule"]
        pos=[temporal_base+i for i,x in enumerate(encode(tok+1)) if x]
        groups=[pos] if schedule=="simultaneous" else [[p] for p in sorted(pos,reverse=(schedule=="high_to_low"))]
        for g in groups:
            if len(g)>1: c.inject_positions(g)
            elif g: c.inject(g[0],1)
        expected=int(rec["commit"]["state_hash32"]); actual=state_hash32(c.snapshot())
        if actual!=expected: errors.append({"step":rec.get("step"),"expected":expected,"actual":actual})
    return {"ok":not errors,"errors":errors,"final_hash32":state_hash32(c.snapshot()),"steps":len(records)}
