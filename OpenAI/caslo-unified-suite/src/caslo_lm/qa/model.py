from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable
import hashlib

from caslo_lm.corpus.natural import ExactLexicalTokenizer, prepare_document
from caslo_lm.corpus.shards import CorpusRecord
from caslo_lm.memory.natural_hierarchy import NaturalHierarchyMemory
from caslo_lm.memory.semantic_retrieve import StructuralSemanticIndex
from caslo_lm.memory.compact_ngram import CompactNGramMemory
from caslo_lm.memory.backoff_ladder import BackoffLadderMemory
from caslo_lm.generation.natural_model import NaturalHierarchicalCASLOModel
from caslo_lm.generation.interact import interact_candidate

from .intent import QuestionIntent, classify_question
from .extract import extract_answer


@dataclass(frozen=True)
class Evidence:
    rank: int
    node_id: int
    template_id: str
    kind: str
    source_position: int
    score: int
    semantic_depth: int
    matched_terms: tuple[str, ...]
    matched_entities: tuple[str, ...]
    text: str
    source: str | None = None
    shard_id: str | None = None

    def to_dict(self) -> dict:
        return {
            "rank": self.rank,
            "node_id": self.node_id,
            "template_id": self.template_id,
            "kind": self.kind,
            "source_position": self.source_position,
            "score": self.score,
            "semantic_depth": self.semantic_depth,
            "matched_terms": list(self.matched_terms),
            "matched_entities": list(self.matched_entities),
            "text": self.text,
            "source": self.source,
            "shard_id": self.shard_id,
        }


@dataclass(frozen=True)
class AnswerCandidate:
    answer: str
    mode: str
    evidence_rank: int
    evidence_node_id: int
    semantic_score: int
    semantic_depth: int
    type_score: int
    total_score: int

    def to_dict(self) -> dict:
        return self.__dict__.copy()


@dataclass
class QAResult:
    question: str
    supported: bool
    answer: str
    intent: QuestionIntent
    evidence: list[Evidence] = field(default_factory=list)
    candidates: list[AnswerCandidate] = field(default_factory=list)
    reason: str = ""
    physical_trace: list[dict] = field(default_factory=list)
    ladder_check: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "question": self.question,
            "supported": self.supported,
            "answer": self.answer,
            "intent": self.intent.to_dict(),
            "reason": self.reason,
            "evidence": [x.to_dict() for x in self.evidence],
            "candidates": [x.to_dict() for x in self.candidates],
            "physical_trace": list(self.physical_trace),
            "ladder_check": dict(self.ladder_check),
        }


class CASLOQuestionAnswerer:
    """Evidence-first QA over the CASLO natural hierarchy.

    Query semantics are deterministic and inspectable.  Answers are extractive spans/sentences
    from retrieved corpus evidence.  Every emitted answer token is then realized through the
    same schedule-aware Fibbinary physical engine used by the language-model experiments.
    """

    def __init__(self, records: Iterable[CorpusRecord], *, anchor_len: int = 12, width: int = 2048,
                 temporal_base: int = 32, local_context: int = 4,
                 ladder_order: int = 8):
        self.records = list(records)
        if not self.records:
            raise ValueError("QA corpus is empty")
        # Include titles in vocabulary and reserve a small stable QA control lexicon.  Unknown
        # query words can still be appended deterministically at session time.
        qa_control = [
            "who whom whose what which when where why how many much long old happened happen after before",
            "according to the indexed data answer question evidence source document paragraph sentence",
        ]
        self.tokenizer = ExactLexicalTokenizer().fit(
            [r.text for r in self.records] + [r.title for r in self.records] + qa_control
        )
        self.hierarchy = NaturalHierarchyMemory(self.tokenizer, anchor_len=anchor_len)
        self.local = CompactNGramMemory(max_context=local_context)
        # The (n, m) delta-gram ladder (memory/backoff_ladder.py): exact
        # orders ladder_order..floor first, then mixed exact+pooled keys,
        # under the ordering law "every M(e, n) before E(e)". Additive.
        self.ladder = BackoffLadderMemory(max_order=ladder_order, vocab=None)
        self.model = NaturalHierarchicalCASLOModel(self.tokenizer, self.hierarchy, self.local,
                                                   width=width, temporal_base=temporal_base, tail_len=128)
        self.meta_by_template: dict[str, CorpusRecord] = {}
        for r in self.records:
            d = prepare_document(r.record_id, r.title, r.text, self.tokenizer)
            self.meta_by_template[d.template_id] = r
            self.model.observe_document(d)
            self.local.observe(d.token_ids)
            self.ladder.observe(d.token_ids)
        self.model.finalize_context()
        self.index = StructuralSemanticIndex(self.hierarchy).build()

    def stats(self) -> dict:
        shards=sorted({r.shard_id for r in self.records})
        return {
            "records": len(self.records),
            "shards": len(shards),
            "shard_ids": shards,
            "hierarchy": self.hierarchy.stats(),
            "semantic_index_records": len(self.index.records),
            "vocab_size": self.tokenizer.vocab_size,
        }

    def _evidence(self, question: str, top_k: int) -> list[Evidence]:
        lookup, ranked = self.index.retrieve(question, top_k=max(top_k, 8))
        out=[]
        for i,row in enumerate(ranked[:top_k]):
            nid=int(row["node_id"])
            node=self.hierarchy.nodes[nid]
            meta=self.meta_by_template.get(node.template_id)
            out.append(Evidence(
                i+1,nid,node.template_id,node.kind,node.start_token,int(row["score"]),
                int(row["semantic_depth"]),tuple(row.get("matched_terms",())),
                tuple(row.get("matched_entities",())),self.hierarchy.record_text(nid),
                meta.source if meta else None, meta.shard_id if meta else None,
            ))
        return out

    @staticmethod
    def _support_gate(evidence: list[Evidence]) -> tuple[bool,str]:
        if not evidence:
            return False,"no semantic evidence matched"
        top=evidence[0]
        strong_terms=len(top.matched_terms)
        strong_entities=len(top.matched_entities)
        if top.score < 32:
            return False,"top evidence score below support threshold"
        if strong_terms < 2 and strong_entities < 1:
            return False,"too little independent lexical/entity evidence"
        if len(evidence) > 1:
            second=next((e for e in evidence[1:] if e.template_id != top.template_id), None)
            # Paragraph/sentence variants of the same source are corroborating structure, not
            # independent ambiguity. Only compare against a different source template.
            if second is not None and strong_terms <= 2 and strong_entities == 0 and top.score <= second.score + 8:
                return False,"retrieval is ambiguous at current evidence depth"
        return True,"supported by indexed evidence"

    def _physicalize(self, text: str, *, role: str, capture_first: int = 1) -> list[dict]:
        # Extend vocabulary deterministically for any punctuation/word not seen in corpus.
        # Question and answer are both event-sourced into the same physical landing state.
        ids=self.tokenizer.encode(text, add_new=True)
        trace=[]
        for i,tok in enumerate(ids):
            current=self.model.fabric.snapshot()
            interaction=interact_candidate(current,tok,1,1,self.model.width,self.model.temporal_base)
            commit=self.model._commit(tok, interaction.best_schedule)
            row={
                "role": role,
                "token_id":tok,"token_text":self.tokenizer.piece(tok),
                "schedule":interaction.best_schedule,"activity_proxy":interaction.activity_proxy,
                "cycles":interaction.cycles,"rules":interaction.rules,"touched":interaction.touched,
                "commit":commit,
            }
            if i < capture_first:
                row["schedule_cascades"]=[self.model._run_schedule_trace(current,tok,s) for s in (
                    "simultaneous","low_to_high","high_to_low")]
            trace.append(row)
        return trace

    def ask(self, question: str, *, top_k: int = 5, physicalize: bool = True) -> QAResult:
        q=question.strip()
        if not q:
            return QAResult(q,False,"",classify_question("what"),reason="empty question")
        intent=classify_question(q)
        qtrace=self._physicalize(q, role="question", capture_first=1) if physicalize else []
        evidence=self._evidence(q,top_k)
        supported,reason=self._support_gate(evidence)
        if not supported:
            return QAResult(q,False,"Not supported by indexed data.",intent,evidence=evidence,reason=reason,physical_trace=qtrace)
        cands=[]
        for ev in evidence:
            ans,mode,type_score=extract_answer(intent,ev.text)
            if not ans.strip():
                continue
            total=ev.score + 32*ev.semantic_depth + type_score
            cands.append(AnswerCandidate(ans.strip(),mode,ev.rank,ev.node_id,ev.score,
                                         ev.semantic_depth,type_score,total))
        if not cands:
            return QAResult(q,False,"Not supported by indexed data.",intent,evidence=evidence,
                            reason="retrieval succeeded but no extractive answer span was found", physical_trace=qtrace)
        cands.sort(key=lambda x:(-x.total_score,x.evidence_rank,len(x.answer)))
        winner=cands[0]
        atrace=self._physicalize(winner.answer, role="answer", capture_first=1) if physicalize else []
        lad=self._ladder_check(winner.answer)
        return QAResult(q,True,winner.answer,intent,evidence=evidence,candidates=cands,
                        reason=reason,physical_trace=qtrace+atrace,ladder_check=lad)

    def _ladder_check(self, answer: str) -> dict:
        """Replay the answer's token stream through the (n, m) ladder over
        corpus memory: per token, which arm serves and whether the ladder's
        top candidate agrees with the answer's actual next token. High
        agreement = a corpus-attested continuation; low agreement flags an
        extractive span the local statistics do not support."""
        ids=self.tokenizer.encode(answer)
        if len(ids) < 3:
            return {"tokens": len(ids), "checked": 0}
        agree=0; arms={}
        for i in range(1, len(ids)):
            sv=self.ladder.serve(ids[:i])
            arms[sv.arm]=arms.get(sv.arm,0)+1
            if sv.candidates and sv.candidates[0][0]==ids[i]:
                agree+=1
        return {"tokens": len(ids), "checked": len(ids)-1,
                "agreement": round(agree/(len(ids)-1), 4),
                "arms": arms}
