from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
import re
from typing import Iterable

from .natural_hierarchy import NaturalHierarchyMemory

_WORD_RE = re.compile(r"[A-Za-z0-9]+(?:[’'][A-Za-z]+)?", re.UNICODE)
_CAP_RE = re.compile(r"\b(?:[A-Z][A-Za-z’'-]*)(?:\s+[A-Z][A-Za-z’'-]*)*\b")

_STOP = {
    "a","an","and","are","as","at","be","been","being","but","by","can","could","did","do","does","for","from",
    "had","has","have","he","her","hers","him","his","how","i","if","in","into","is","it","its","me","my","no",
    "not","of","on","or","our","ours","she","so","than","that","the","their","theirs","them","then","there","these",
    "they","this","those","to","too","up","us","was","we","were","what","when","where","which","who","why","will",
    "with","would","you","your","yours","very","really","just","after","before","about","out","over","under","again"
}


def _stem(w: str) -> str:
    w = w.lower().replace("’", "'")
    if w.endswith("'s") and len(w) > 4:
        w = w[:-2]
    # Intentionally conservative deterministic morphology; no learned embeddings.
    for suf in ("ingly", "edly", "ing", "ied", "ed", "ies", "es", "s"):
        if w.endswith(suf) and len(w) - len(suf) >= 4:
            if suf == "ies":
                return w[:-3] + "y"
            if suf == "ied":
                return w[:-3] + "y"
            return w[:-len(suf)]
    return w


def _features(text: str) -> dict:
    raw = _WORD_RE.findall(text)
    norm = [_stem(x) for x in raw]
    content = [x for x in norm if x not in _STOP and len(x) > 1]
    entities = []
    for e in _CAP_RE.findall(text):
        parts = [_stem(x) for x in _WORD_RE.findall(e)]
        parts = [x for x in parts if x not in _STOP]
        if parts:
            entities.append(" ".join(parts))
    nums = [x for x in norm if x.isdigit()]
    bigrams = list(zip(content, content[1:]))
    return {
        "words": tuple(norm),
        "content": tuple(content),
        "content_set": frozenset(content),
        "entities": frozenset(entities),
        "numbers": frozenset(nums),
        "bigrams": frozenset(bigrams),
    }


def _order_agreement(query: tuple[str, ...], doc: tuple[str, ...], common: set[str]) -> int:
    # Count pairwise order agreements among first occurrences of shared content terms.
    uq=[]
    seen=set()
    for x in query:
        if x in common and x not in seen:
            seen.add(x); uq.append(x)
    if len(uq) < 2:
        return 0
    pos={}
    for i,x in enumerate(doc):
        if x in common and x not in pos:
            pos[x]=i
    score=0
    for i,a in enumerate(uq):
        pa=pos.get(a)
        if pa is None: continue
        for b in uq[i+1:]:
            pb=pos.get(b)
            if pb is not None and pa < pb:
                score += 1
    return score


@dataclass(frozen=True)
class SemanticRecord:
    record_id: int
    node_id: int
    kind: str
    template_id: str
    text: str
    content: tuple[str, ...]
    content_set: frozenset[str]
    entities: frozenset[str]
    numbers: frozenset[str]
    bigrams: frozenset[tuple[str,str]]


@dataclass(frozen=True)
class SemanticLookup:
    found: bool
    node_id: int | None
    kind: str | None
    source_position: int | None
    distance: int | None
    hierarchy_path: tuple[int, ...]
    hierarchy_kinds: tuple[str, ...]
    candidate_count: int
    score: int
    semantic_depth: int
    matched_terms: tuple[str, ...]
    matched_entities: tuple[str, ...]
    matched_bigrams: int
    order_agreement: int
    query_text: str
    record_text: str | None
    exact_anchor_found: bool = False

    def to_dict(self) -> dict:
        return {
            "found": self.found,
            "node_id": self.node_id,
            "kind": self.kind,
            "source_position": self.source_position,
            "distance": self.distance,
            "hierarchy_path": list(self.hierarchy_path),
            "hierarchy_kinds": list(self.hierarchy_kinds),
            "candidate_count": self.candidate_count,
            "score": self.score,
            "semantic_depth": self.semantic_depth,
            "matched_terms": list(self.matched_terms),
            "matched_entities": list(self.matched_entities),
            "matched_bigrams": self.matched_bigrams,
            "order_agreement": self.order_agreement,
            "query_text": self.query_text,
            "exact_anchor_found": self.exact_anchor_found,
        }


class StructuralSemanticIndex:
    """Deterministic integer structural retriever over CASLO hierarchy nodes.

    This is deliberately not an embedding model.  It derives inspectable features from
    language structure: normalized content terms, named spans, numbers, adjacent content
    relations, and relative term order.  Candidate discovery uses inverted indices; no
    full-history scan is required at query time.
    """

    def __init__(self, hierarchy: NaturalHierarchyMemory, *, kinds=("sentence","paragraph")):
        self.hierarchy=hierarchy
        self.kinds=tuple(kinds)
        self.records: list[SemanticRecord]=[]
        self.term_index: dict[str,set[int]]=defaultdict(set)
        self.entity_index: dict[str,set[int]]=defaultdict(set)
        self.df: Counter[str]=Counter()
        self._built=False

    def build(self) -> "StructuralSemanticIndex":
        self.records.clear(); self.term_index.clear(); self.entity_index.clear(); self.df.clear()
        seen=set()
        for nid,n in sorted(self.hierarchy.nodes.items()):
            if n.kind not in self.kinds:
                continue
            sig=(n.template_id,n.kind,n.rel_start,n.rel_end)
            if sig in seen:
                continue
            seen.add(sig)
            text=self.hierarchy.record_text(nid)
            f=_features(text)
            rid=len(self.records)
            rec=SemanticRecord(rid,nid,n.kind,n.template_id,text,f["content"],f["content_set"],f["entities"],f["numbers"],f["bigrams"])
            self.records.append(rec)
            for t in rec.content_set:
                self.term_index[t].add(rid); self.df[t]+=1
            for e in rec.entities:
                self.entity_index[e].add(rid)
        self._built=True
        return self

    def _score(self, qf: dict, rec: SemanticRecord) -> tuple[int,int,tuple[str,...],tuple[str,...],int,int]:
        common=set(qf["content_set"]) & set(rec.content_set)
        if not common:
            return (0,0,(),(),0,0)
        n=max(1,len(self.records))
        rarity=0
        for t in common:
            df=max(1,self.df.get(t,1))
            rarity += min(64, max(1, n // df))
        ents=tuple(sorted(set(qf["entities"]) & set(rec.entities)))
        big=len(set(qf["bigrams"]) & set(rec.bigrams))
        nums=len(set(qf["numbers"]) & set(rec.numbers))
        order=_order_agreement(tuple(qf["content"]),rec.content,common)
        # Integer-only evidence hierarchy. Rarity and entities dominate; bigrams/order refine ties.
        score = 16*rarity + 96*len(ents) + 24*nums + 12*big + 3*order + 8*len(common)
        # Semantic depth is an interpretable replacement for exact-prefix depth.
        depth = len(common) + 2*len(ents) + nums + min(8,big) + min(12,order//2)
        return score,depth,tuple(sorted(common)),ents,big,order

    def retrieve(self, query_text: str, *, top_k: int=5) -> tuple[SemanticLookup, list[dict]]:
        if not self._built:
            self.build()
        qf=_features(query_text)
        cands=set()
        for t in qf["content_set"]:
            cands.update(self.term_index.get(t,()))
        for e in qf["entities"]:
            cands.update(self.entity_index.get(e,()))
        if not cands:
            cands=set(range(len(self.records)))
        rows=[]
        for rid in cands:
            rec=self.records[rid]
            score,depth,terms,ents,big,order=self._score(qf,rec)
            if score <= 0:
                continue
            n=self.hierarchy.nodes[rec.node_id]
            rows.append((score,depth,len(terms),big,order,-n.start_token,rec,terms,ents))
        rows.sort(key=lambda x:(-x[0],-x[1],-x[2],-x[3],-x[4],-x[5],x[6].record_id))
        details=[]
        for row in rows[:max(1,int(top_k))]:
            score,depth,_,big,order,_,rec,terms,ents=row
            n=self.hierarchy.nodes[rec.node_id]
            details.append({"node_id":rec.node_id,"kind":rec.kind,"template_id":rec.template_id,"score":score,
                            "semantic_depth":depth,"matched_terms":list(terms),"matched_entities":list(ents),
                            "matched_bigrams":big,"order_agreement":order,"source_position":n.start_token})
        if not rows:
            return SemanticLookup(False,None,None,None,None,(),(),len(cands),0,0,(),(),0,0,query_text,None),details
        score,depth,_,big,order,_,rec,terms,ents=rows[0]
        n=self.hierarchy.nodes[rec.node_id]
        path=[n.node_id]; kinds=[n.kind]; p=n.parent_id
        while p is not None:
            path.append(p); kinds.append(self.hierarchy.nodes[p].kind); p=self.hierarchy.nodes[p].parent_id
        lookup=SemanticLookup(True,n.node_id,n.kind,n.start_token,self.hierarchy.total_tokens-n.start_token,
                              tuple(path),tuple(kinds),len(cands),score,depth,terms,ents,big,order,query_text,rec.text)
        return lookup,details

    def continuation_after_match(self, lookup: SemanticLookup) -> tuple[int,...]:
        if not lookup.found or lookup.node_id is None:
            return ()
        n=self.hierarchy.nodes[lookup.node_id]
        doc=self.hierarchy.templates[n.template_id]
        if n.kind == "sentence" and n.parent_id is not None:
            parent=self.hierarchy.nodes[n.parent_id]
            a=n.content_end; b=parent.content_end
        else:
            # For a paragraph match, continue from its first sentence if available; otherwise after half the record is not defined.
            children=[self.hierarchy.nodes[c] for c in n.children if self.hierarchy.nodes[c].kind=="sentence"]
            if children:
                first=min(children,key=lambda x:x.content_start); a=first.content_end; b=n.content_end
            else:
                return ()
        while a < b and doc.token_texts[a].isspace():
            a += 1
        return tuple(doc.token_ids[a:b])
