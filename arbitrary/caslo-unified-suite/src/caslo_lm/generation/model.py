from __future__ import annotations
from dataclasses import dataclass, field
from caslo_live.canonicalizer import Canonicalizer, state_hash32
from caslo_live.zeckendorf import encode, bitstring
from caslo_live.scheduler import run_schedule
from caslo_lm.memory.retrieve import retrieve
from .interact import interact_candidate
from .resolve import resolve

@dataclass
class GenerationState:
    history: list[int] = field(default_factory=list)
    step: int = 0

class CASLOModel:
    def __init__(self,memory,width: int=2048,temporal_base: int=32):
        self.memory=memory; self.width=int(width); self.temporal_base=int(temporal_base)
        self.fabric=Canonicalizer(self.width); self.state=GenerationState()
        self.trace=[]

    def reset(self):
        self.fabric=Canonicalizer(self.width); self.state=GenerationState(); self.trace=[]

    def _positions(self,token_id):
        return [self.temporal_base+i for i,x in enumerate(encode(int(token_id)+1)) if x]

    def _commit_with_schedule(self,token_id,schedule):
        pos=self._positions(token_id)
        groups=[pos] if schedule=="simultaneous" else [[p] for p in sorted(pos,reverse=(schedule=="high_to_low"))]
        events=[]; rules=cycles=0; touched=set()
        for g in groups:
            if not g: continue
            r=self.fabric.inject_positions(g) if len(g)>1 else self.fabric.inject(g[0],1)
            events.extend(e.to_dict() for e in r.events); rules+=r.rules; cycles+=r.cycles; touched.update(r.touched)
        return events,{"rules":rules,"cycles":cycles,"touched":len(touched)}

    def commit_token(self,token_id: int,schedule: str="simultaneous"):
        before=self.fabric.snapshot(); events,metrics=self._commit_with_schedule(token_id,schedule)
        self.state.history.append(int(token_id)); self.state.step+=1
        return {"token_id":int(token_id),"schedule":schedule,"before":bitstring(before),"after":bitstring(self.fabric.snapshot()),
                "state_hash32":state_hash32(self.fabric.snapshot()),"metrics":metrics,"events":events}

    def prime(self,tokens):
        for t in tokens: self.commit_token(int(t),"simultaneous")
        return self

    def generate_step(self):
        r=retrieve(self.state.history,self.memory)
        if not r.candidates: raise RuntimeError("memory has no reachable continuation")
        current=self.fabric.snapshot()
        interactions=[interact_candidate(current,c.token_id,c.support,r.depth,self.width,self.temporal_base) for c in r.candidates]
        winner=resolve(interactions)
        commit=self.commit_token(winner.token_id,winner.best_schedule)
        record={"step":self.state.step,"retrieval":r.to_dict(),"candidates":[x.to_dict() for x in interactions],
                "winner":winner.to_dict(),"commit":commit}
        self.trace.append(record)
        return winner.token_id,record

    def generate(self,max_new_tokens: int=32,stop_token: int|None=None):
        out=[]
        for _ in range(int(max_new_tokens)):
            tok,_=self.generate_step(); out.append(tok)
            if stop_token is not None and tok==stop_token: break
        return out
