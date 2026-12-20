from __future__ import annotations
from dataclasses import dataclass
from caslo_live.zeckendorf import bitstring, encode
from .store import LanguageMemory

@dataclass(frozen=True)
class Candidate:
    token_id: int
    support: int
    support_address: tuple[int,...]

@dataclass(frozen=True)
class RetrievalResult:
    depth: int
    node_id: int
    node_address: tuple[int,...]
    candidates: tuple[Candidate,...]
    touched_nodes: tuple[int,...]

    def to_dict(self):
        return {"depth":self.depth,"node_id":self.node_id,"node_address":bitstring(self.node_address),
                "candidates":[{"token_id":c.token_id,"support":c.support,"support_address":bitstring(c.support_address)} for c in self.candidates],
                "touched_nodes":list(self.touched_nodes)}

def retrieve(history, memory: LanguageMemory) -> RetrievalResult:
    h=[int(x) for x in history]
    touched=[]
    for depth in range(min(memory.max_context,len(h)),0,-1):
        node=memory.walk(h[-depth:])
        if node is not None:
            touched.append(node.node_id)
            if node.continuations:
                cs=tuple(Candidate(int(tok),int(cnt),encode(int(cnt))) for tok,cnt in sorted(node.continuations.items()))
                return RetrievalResult(depth,node.node_id,node.address,cs,tuple(touched))
    root=memory.nodes[0]; touched.append(0)
    cs=tuple(Candidate(int(tok),int(cnt),encode(int(cnt))) for tok,cnt in sorted(root.continuations.items()))
    return RetrievalResult(0,0,root.address,cs,tuple(touched))
