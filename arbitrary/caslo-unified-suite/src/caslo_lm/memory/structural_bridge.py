from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from caslo_lm.corpus.natural import ExactLexicalTokenizer, prepare_document
from caslo_lm.corpus.shards import CorpusRecord
from .natural_hierarchy import NaturalHierarchyMemory
from .semantic_retrieve import StructuralSemanticIndex


@dataclass(frozen=True)
class StructuralSuggestion:
    node_id: int
    sequence: tuple[int,...]
    score: int
    semantic_depth: int
    source_position: int
    template_id: str
    shard_id: str | None
    source: str | None
    evidence_text: str
    query_text: str

    def to_dict(self): return self.__dict__.copy() | {"sequence":list(self.sequence)}


class StructuralBridge:
    """Orbit-triggered hierarchy/semantic bridge for free generation.

    This is not an embedding layer. It reuses the deterministic integer structural index
    and opens a provenance-backed continuation from a semantically related hierarchy node.
    Each node is admitted at most once per run by the caller, preventing the bridge itself
    from becoming a single-node attractor.
    """
    def __init__(self, records: Iterable[CorpusRecord], tokenizer: ExactLexicalTokenizer, *, anchor_len: int=8):
        self.records=list(records); self.tokenizer=tokenizer
        self.hierarchy=NaturalHierarchyMemory(tokenizer,anchor_len=anchor_len)
        self.meta={}
        for r in self.records:
            d=prepare_document(r.record_id,r.title,r.text,tokenizer)
            self.hierarchy.observe_document(d); self.meta[r.record_id]=r
        self.index=StructuralSemanticIndex(self.hierarchy).build()

    def _continuation(self,nid:int)->tuple[int,...]:
        n=self.hierarchy.nodes[int(nid)]; doc=self.hierarchy.templates[n.template_id]
        if n.kind=='sentence' and n.parent_id is not None:
            parent=self.hierarchy.nodes[n.parent_id]; a=n.content_end; b=parent.content_end
        elif n.kind=='paragraph':
            children=[self.hierarchy.nodes[c] for c in n.children if self.hierarchy.nodes[c].kind=='sentence']
            if not children:return ()
            first=min(children,key=lambda x:x.content_start);a=first.content_end;b=n.content_end
        else:return ()
        # Preserve source separators; the bridge must not silently concatenate words.
        return tuple(doc.token_ids[a:b])

    def suggest(self, query_text:str, *, excluded_nodes:set[int]|None=None, top_k:int=12)->StructuralSuggestion|None:
        excluded=excluded_nodes or set(); lookup,ranked=self.index.retrieve(query_text,top_k=top_k)
        for row in ranked:
            nid=int(row['node_id'])
            if nid in excluded:continue
            seq=self._continuation(nid)
            if not seq:continue
            n=self.hierarchy.nodes[nid]; rec=self.meta.get(n.template_id)
            return StructuralSuggestion(nid,seq,int(row['score']),int(row['semantic_depth']),int(row['source_position']),n.template_id,
                                        rec.shard_id if rec else None,rec.source if rec else None,self.hierarchy.record_text(nid),query_text)
        return None
