from __future__ import annotations
from dataclasses import dataclass
from caslo_live.scheduler import compare_schedules
from caslo_live.zeckendorf import encode, bitstring

@dataclass(frozen=True)
class CandidateInteraction:
    token_id: int
    support: int
    context_depth: int
    token_address: tuple[int,...]
    schedules: dict
    best_schedule: str
    activity_proxy: int
    cycles: int
    rules: int
    touched: int
    resulting_state: str

    def to_dict(self):
        return {"token_id":self.token_id,"support":self.support,"support_address":bitstring(encode(self.support)),
                "context_depth":self.context_depth,"token_address":bitstring(self.token_address),"best_schedule":self.best_schedule,
                "activity_proxy":self.activity_proxy,"cycles":self.cycles,"rules":self.rules,"touched":self.touched,
                "resulting_state":self.resulting_state,"schedules":self.schedules}

def interact_candidate(current_state, token_id: int, support: int, context_depth: int, width: int=2048, temporal_base: int=32) -> CandidateInteraction:
    addr=encode(int(token_id)+1)
    positions=[temporal_base+i for i,x in enumerate(addr) if x]
    cmp=compare_schedules(current_state,positions,width)
    rows={r["schedule"]:r for r in cmp["schedules"]}
    best=rows[cmp["best"]]
    return CandidateInteraction(int(token_id),int(support),int(context_depth),addr,cmp,cmp["best"],int(best["activity_proxy"]),int(best["cycles"]),int(best["rules"]),int(best["touched"]),best["final_state"])
