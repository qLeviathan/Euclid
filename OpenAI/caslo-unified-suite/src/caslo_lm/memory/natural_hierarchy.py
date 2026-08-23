from __future__ import annotations

from dataclasses import dataclass, field
from collections import defaultdict
from typing import Iterable

from caslo_live.zeckendorf import encode, bitstring
from caslo_lm.corpus.natural import ExactLexicalTokenizer, PreparedDocument, PreparedSpan


@dataclass
class NaturalNode:
    node_id: int
    kind: str
    template_id: str
    instance_id: int
    start_token: int
    end_token: int
    rel_start: int
    rel_end: int
    parent_id: int | None
    children: list[int] = field(default_factory=list)
    anchor: tuple[int, ...] = ()
    content_start: int = 0
    content_end: int = 0

    @property
    def address(self) -> tuple[int, ...]:
        return encode(self.node_id + 1)

    def to_summary(self) -> dict:
        return {
            "node_id": self.node_id,
            "kind": self.kind,
            "template_id": self.template_id,
            "instance_id": self.instance_id,
            "start_token": self.start_token,
            "end_token": self.end_token,
            "parent_id": self.parent_id,
            "children": len(self.children),
            "address": bitstring(self.address),
            "anchor": list(self.anchor),
        }


@dataclass(frozen=True)
class NaturalLookup:
    found: bool
    node_id: int | None
    kind: str | None
    source_position: int | None
    distance: int | None
    hierarchy_path: tuple[int, ...]
    hierarchy_kinds: tuple[str, ...]
    candidate_count: int
    anchor: tuple[int, ...]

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
            "anchor": list(self.anchor),
        }


class NaturalHierarchyMemory:
    """Document→paragraph→sentence structural memory with Zeckendorf addresses.

    The full text lives once in PreparedDocument templates.  Context instances store
    interval/provenance nodes and an associative anchor index.  Retrieval resolves an
    exact ordered anchor to a sentence or paragraph and then exposes its parent path,
    so distant lookup work is independent of the number of intervening tokens.
    """

    def __init__(self, tokenizer: ExactLexicalTokenizer, *, anchor_len: int = 16):
        if anchor_len < 4:
            raise ValueError("anchor_len must be >= 4")
        self.tokenizer = tokenizer
        self.anchor_len = int(anchor_len)
        self.templates: dict[str, PreparedDocument] = {}
        self.nodes: dict[int, NaturalNode] = {}
        self.anchor_index: dict[str, dict[tuple[int, ...], list[int]]] = {
            "sentence": defaultdict(list), "paragraph": defaultdict(list)
        }
        self.next_node_id = 1
        self.next_instance_id = 1
        self.total_tokens = 0
        self.documents = 0
        self.paragraphs = 0
        self.sentences = 0

    def register_template(self, doc: PreparedDocument) -> None:
        self.templates[doc.template_id] = doc

    def _content_bounds(self, doc: PreparedDocument, span: PreparedSpan) -> tuple[int, int]:
        a, b = span.start_token, span.end_token
        while a < b and doc.token_texts[a].isspace():
            a += 1
        while b > a and doc.token_texts[b - 1].isspace():
            b -= 1
        return a, b

    def _new_node(self, **kwargs) -> NaturalNode:
        nid = self.next_node_id
        self.next_node_id += 1
        n = NaturalNode(node_id=nid, **kwargs)
        self.nodes[nid] = n
        return n

    def observe_document(self, doc: PreparedDocument) -> int:
        if doc.template_id not in self.templates:
            self.register_template(doc)
        base = self.total_tokens
        instance = self.next_instance_id
        self.next_instance_id += 1

        dspan = next(s for s in doc.spans if s.kind == "document")
        dnode = self._new_node(kind="document", template_id=doc.template_id, instance_id=instance,
                               start_token=base, end_token=base + doc.token_count,
                               rel_start=0, rel_end=doc.token_count, parent_id=None,
                               content_start=0, content_end=doc.token_count)
        para_nodes: dict[int, int] = {}
        for ps in (s for s in doc.spans if s.kind == "paragraph"):
            ca, cb = self._content_bounds(doc, ps)
            anchor = tuple(doc.token_ids[ca:min(cb, ca + self.anchor_len)])
            pnode = self._new_node(kind="paragraph", template_id=doc.template_id, instance_id=instance,
                                   start_token=base + ca, end_token=base + cb,
                                   rel_start=ps.start_token, rel_end=ps.end_token, parent_id=dnode.node_id,
                                   anchor=anchor if len(anchor) == self.anchor_len else (),
                                   content_start=ca, content_end=cb)
            dnode.children.append(pnode.node_id)
            para_nodes[ps.ordinal] = pnode.node_id
            self.paragraphs += 1
            if pnode.anchor:
                self.anchor_index["paragraph"][pnode.anchor].append(pnode.node_id)

        for ss in (s for s in doc.spans if s.kind == "sentence"):
            ca, cb = self._content_bounds(doc, ss)
            parent = para_nodes.get(int(ss.parent_ordinal))
            anchor = tuple(doc.token_ids[ca:min(cb, ca + self.anchor_len)])
            snode = self._new_node(kind="sentence", template_id=doc.template_id, instance_id=instance,
                                   start_token=base + ca, end_token=base + cb,
                                   rel_start=ss.start_token, rel_end=ss.end_token, parent_id=parent,
                                   anchor=anchor if len(anchor) == self.anchor_len else (),
                                   content_start=ca, content_end=cb)
            if parent is not None:
                self.nodes[parent].children.append(snode.node_id)
            self.sentences += 1
            if snode.anchor:
                self.anchor_index["sentence"][snode.anchor].append(snode.node_id)

        self.total_tokens += doc.token_count
        self.documents += 1
        return dnode.node_id

    def lookup_anchor(self, prompt_tokens: Iterable[int], *, prefer=("paragraph", "sentence")) -> NaturalLookup:
        q = tuple(int(x) for x in prompt_tokens)
        if len(q) < self.anchor_len:
            return NaturalLookup(False, None, None, None, None, (), (), 0, q)
        # The demo uses exactly an anchor-sized prompt; allowing suffix keeps the method usable interactively.
        key = q[-self.anchor_len:]
        for kind in prefer:
            ids = self.anchor_index[kind].get(key, ())
            if ids:
                # Prefer earliest occurrence to make causal distance explicit and avoid nearest-repeat shortcuts.
                nid = min(ids, key=lambda i: self.nodes[i].start_token)
                n = self.nodes[nid]
                path = [nid]
                kinds = [n.kind]
                p = n.parent_id
                while p is not None:
                    path.append(p)
                    kinds.append(self.nodes[p].kind)
                    p = self.nodes[p].parent_id
                return NaturalLookup(True, nid, kind, n.start_token,
                                     self.total_tokens - n.start_token,
                                     tuple(path), tuple(kinds), len(ids), key)
        return NaturalLookup(False, None, None, None, None, (), (), 0, key)

    def record_tokens(self, node_id: int) -> tuple[int, ...]:
        n = self.nodes[int(node_id)]
        d = self.templates[n.template_id]
        return tuple(d.token_ids[n.content_start:n.content_end])

    def record_text(self, node_id: int) -> str:
        return self.tokenizer.decode(self.record_tokens(node_id))

    def continuation_from_anchor(self, node_id: int) -> tuple[int, ...]:
        seq = self.record_tokens(node_id)
        return seq[self.anchor_len:]

    def stats(self) -> dict:
        return {
            "tokens": self.total_tokens,
            "templates": len(self.templates),
            "document_instances": self.documents,
            "paragraph_nodes": self.paragraphs,
            "sentence_nodes": self.sentences,
            "total_nodes": len(self.nodes),
            "paragraph_anchors": len(self.anchor_index["paragraph"]),
            "sentence_anchors": len(self.anchor_index["sentence"]),
            "anchor_len": self.anchor_len,
        }
