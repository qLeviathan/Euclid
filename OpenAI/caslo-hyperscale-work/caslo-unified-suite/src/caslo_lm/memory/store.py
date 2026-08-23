from __future__ import annotations
from collections import Counter
from dataclasses import dataclass, field
from caslo_live.zeckendorf import encode, bitstring

@dataclass
class MemoryNode:
    node_id: int
    parent_id: int | None
    symbol_id: int | None
    depth: int
    children: dict[int,int] = field(default_factory=dict)
    continuations: Counter = field(default_factory=Counter)

    @property
    def address(self) -> tuple[int,...]:
        return encode(self.node_id+1)

    def to_dict(self):
        return {
            "node_id":self.node_id,"parent_id":self.parent_id,"symbol_id":self.symbol_id,"depth":self.depth,
            "children":{str(k):v for k,v in self.children.items()},
            "continuations":{str(k):v for k,v in self.continuations.items()},
            "address":bitstring(self.address),
        }

class LanguageMemory:
    """Exact ordered CASLO memory implemented as a parent-pointer trie.

    The node ID is a stable associative address; its Zeckendorf encoding is the CASLO address exposed to the rest of the system.
    Parent pointers preserve order exactly, avoiding the additive-state collision demonstrated by the earlier ablation.
    """
    def __init__(self,max_context: int=8):
        self.max_context=int(max_context)
        self.nodes={0:MemoryNode(0,None,None,0)}
        self.next_id=1
        self.observations=0
        self.tokens=0

    def _walk_or_create(self, seq) -> MemoryNode:
        node=self.nodes[0]
        for sym in seq:
            sym=int(sym)
            child=node.children.get(sym)
            if child is None:
                child=self.next_id; self.next_id+=1
                self.nodes[child]=MemoryNode(child,node.node_id,sym,node.depth+1)
                node.children[sym]=child
            node=self.nodes[child]
        return node

    def walk(self,seq) -> MemoryNode | None:
        node=self.nodes[0]
        for sym in seq:
            child=node.children.get(int(sym))
            if child is None: return None
            node=self.nodes[child]
        return node

    def observe(self, sequence) -> None:
        seq=[int(x) for x in sequence]
        self.observations += 1; self.tokens += len(seq)
        for i,tok in enumerate(seq):
            # root provides a deterministic unigram fallback
            self.nodes[0].continuations[tok]+=1
            maxd=min(self.max_context,i)
            for depth in range(1,maxd+1):
                ctx=seq[i-depth:i]
                node=self._walk_or_create(ctx)
                node.continuations[tok]+=1

    def reconstruct_node_sequence(self,node_id: int) -> tuple[int,...]:
        seq=[]; node=self.nodes[int(node_id)]
        while node.parent_id is not None:
            seq.append(int(node.symbol_id)); node=self.nodes[node.parent_id]
        return tuple(reversed(seq))

    def to_dict(self) -> dict:
        return {"max_context":self.max_context,"observations":self.observations,"tokens":self.tokens,"nodes":[self.nodes[k].to_dict() for k in sorted(self.nodes)]}

    @classmethod
    def from_dict(cls,d: dict) -> "LanguageMemory":
        m=cls(d["max_context"]); m.nodes={}; m.observations=d.get("observations",0); m.tokens=d.get("tokens",0)
        for row in d["nodes"]:
            n=MemoryNode(int(row["node_id"]),row["parent_id"],row["symbol_id"],int(row["depth"]),
                         {int(k):int(v) for k,v in row.get("children",{}).items()},Counter({int(k):int(v) for k,v in row.get("continuations",{}).items()}))
            m.nodes[n.node_id]=n
        m.next_id=max(m.nodes,default=-1)+1
        return m
