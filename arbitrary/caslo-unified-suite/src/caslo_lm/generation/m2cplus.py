from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from typing import Sequence

from caslo_live.canonicalizer import Canonicalizer, state_hash32
from caslo_live.zeckendorf import encode, bitstring
from caslo_lm.corpus.shards import CorpusRecord
from caslo_lm.memory.fm_pack import CorpusPack
from caslo_lm.memory.live_overlay import FrozenLiveOverlay
from caslo_lm.memory.structural_bridge import StructuralBridge, StructuralSuggestion
from caslo_lm.qa.typed_reasoner import RecursiveTypedRelationAnswerer, TypedQAResult
from .interact import interact_candidate
from .orbit import OrbitMeter
from .arbitration import DomainInteraction, frozen_m2_arbitrate, tri_domain_arbitrate, tri_domain_v2_arbitrate


@dataclass
class ReasoningCursor:
    result: TypedQAResult
    token_ids: tuple[int, ...]
    offset: int = 0

    @property
    def active(self): return self.result.supported and self.offset < len(self.token_ids)

    def next_token(self): return int(self.token_ids[self.offset]) if self.active else None


@dataclass
class StructuralCursor:
    suggestion: StructuralSuggestion
    offset: int = 0
    @property
    def active(self): return self.offset < len(self.suggestion.sequence)
    def next_token(self): return int(self.suggestion.sequence[self.offset]) if self.active else None


@dataclass
class M2CPlusRun:
    prompt: str
    policy: str
    generated_text: str
    emitted_tokens: list[int]
    trace: list[dict]
    orbit: dict
    novelty: dict
    reasoning: dict | None
    final_state: str

    def to_dict(self):
        return {"prompt": self.prompt, "policy": self.policy, "generated_text": self.generated_text,
                "emitted_tokens": self.emitted_tokens, "trace": self.trace, "orbit": self.orbit,
                "novelty": self.novelty, "reasoning": self.reasoning, "final_state": self.final_state}


class M2CPlusModel:
    """Three-domain CASLO generation experiment.

    Domain 1: frozen prompt-local LIVE overlay (M-2 control object).
    Domain 2: exact DOCSEP-aware bidirectional FM corpus pack.
    Domain 3: typed relation/proof-DAG reasoning cursor.

    Candidate semantics and physical realization are logged separately on every token.
    """

    def __init__(self, records: list[CorpusRecord], *, pack: CorpusPack | None = None,
                 width: int = 64, temporal_base: int = 8, max_order: int = 8,
                 top_k: int = 8, relation_graph=None):
        self.records = list(records)
        self.pack = pack or CorpusPack.build(self.records)
        self.tokenizer = self.pack.tokenizer
        self.width = int(width)
        self.temporal_base = int(temporal_base)
        self.max_order = int(max_order)
        self.top_k = int(top_k)
        self.reasoner = RecursiveTypedRelationAnswerer(self.records, width=max(128, width), temporal_base=temporal_base, graph=relation_graph, tokenizer=self.tokenizer if relation_graph is not None else None)
        self.structural: StructuralBridge | None = None
        self.fabric = Canonicalizer(self.width)
        self.history: list[int] = []
        self.live: FrozenLiveOverlay | None = None
        self.orbit = OrbitMeter(order=self.max_order)
        self.reasoning: ReasoningCursor | None = None
        self.structural_cursor: StructuralCursor | None = None
        self.structural_nodes_seen: set[int] = set()
        self.prompt_windows: set[tuple[int,...]] = set()
        self.relation_states_seen: set[int] = set()
        self.trace: list[dict] = []

    def _ensure_dynamic_token(self, text: str) -> tuple[int,...]:
        ids = tuple(self.tokenizer.encode(text, add_new=True))
        if self.pack.tape.dtype == 'uint16' and any(x >= self.pack.docsep for x in ids):
            raise OverflowError("dynamic vocabulary reached reserved u16 DOCSEP; rebuild pack with u32 token store")
        return ids

    def _positions(self, token_id: int) -> list[int]:
        out = [self.temporal_base + i for i,b in enumerate(encode(int(token_id)+1)) if b]
        if out and max(out) >= self.width - 2:
            raise OverflowError(f"token delta exceeds W={self.width}; highest position {max(out)}")
        return out

    def _commit(self, token_id: int, schedule: str) -> dict:
        before = self.fabric.snapshot()
        pos = self._positions(token_id)
        groups = [pos] if schedule == 'simultaneous' else [[p] for p in sorted(pos, reverse=(schedule=='high_to_low'))]
        events=[]; rules=cycles=0; touched=set()
        for g in groups:
            if not g: continue
            r = self.fabric.inject_positions(g) if len(g)>1 else self.fabric.inject(g[0],1)
            events.extend(e.to_dict() for e in r.events); rules += r.rules; cycles += r.cycles; touched.update(r.touched)
        after = self.fabric.snapshot()
        self.history.append(int(token_id))
        return {"token_id":int(token_id), "token_text":self.tokenizer.piece(token_id), "schedule":schedule,
                "positions":pos, "before":bitstring(before), "after":bitstring(after), "state_hash32":state_hash32(after),
                "rules":rules, "cycles":cycles, "touched":len(touched), "events":events}

    def start(self, prompt: str, *, reasoning_question: str | None = None) -> dict:
        self.fabric = Canonicalizer(self.width); self.history=[]; self.trace=[]; self.orbit=OrbitMeter(order=self.max_order)
        ids = self._ensure_dynamic_token(prompt)
        self.live = FrozenLiveOverlay(ids, max_order=self.max_order)
        self.prompt_windows = {tuple(ids[i:i+self.max_order]) for i in range(max(0, len(ids)-self.max_order+1))}
        # Prime physical state through the same token transition primitive.
        for tid in ids:
            current = self.fabric.snapshot()
            it = interact_candidate(current, int(tid), 1, 1, self.width, self.temporal_base)
            self._commit(int(tid), it.best_schedule)
        self.trace=[]  # prompt prime is reproducible but not part of generation ledger
        self.reasoning=None; self.structural_cursor=None; self.structural_nodes_seen=set()
        if reasoning_question is not None:
            res = self.reasoner.ask(reasoning_question, physicalize=False)
            if res.supported:
                ans_ids = self._ensure_dynamic_token(res.answer)
                self.reasoning = ReasoningCursor(res, ans_ids)
            else:
                self.reasoning = ReasoningCursor(res, tuple())
        return {"prompt_tokens":len(ids), "reasoning_supported": bool(self.reasoning and self.reasoning.result.supported),
                "state":bitstring(self.fabric.snapshot())}

    def _gather(self) -> tuple[list[DomainInteraction], dict]:
        if self.live is None: raise RuntimeError("call start() first")
        raw: dict[int, dict] = defaultdict(lambda: {"supports":{},"depths":{},"provenance":{}})
        live = self.live.candidates(self.history, top_k=self.top_k, allow_root=False)
        for t,c in live.candidates:
            raw[t]["supports"]["live"] = c; raw[t]["depths"]["live"] = live.order
        corpus = self.pack.exact_candidates(self.history, max_order=self.max_order, top_k=self.top_k, allow_root=False)
        for t,c in corpus.candidates:
            raw[t]["supports"]["corpus"] = c; raw[t]["depths"]["corpus"] = corpus.order
            raw[t]["provenance"]["corpus"] = corpus.to_dict()
        reason_meta=None
        if self.reasoning is not None and self.reasoning.active:
            t=self.reasoning.next_token(); proof=self.reasoning.result.recursive_state or {}
            proof_depth=max(1, int(proof.get('relation_count', len(self.reasoning.result.relations) or 1)))
            # Cursor depth strictly increases inside the admitted proof but remains an integer structural coordinate.
            raw[t]["supports"]["reasoning"] = max(1, len(self.reasoning.result.relations))
            raw[t]["depths"]["reasoning"] = self.max_order + proof_depth + self.reasoning.offset
            raw[t]["provenance"]["reasoning"] = {
                "proof_kind":self.reasoning.result.proof_kind, "relations":self.reasoning.result.relations,
                "branches":self.reasoning.result.branches, "recursive_state":proof,
                "answer_offset":self.reasoning.offset, "answer":self.reasoning.result.answer,
            }
            reason_meta=raw[t]["provenance"]["reasoning"]
        structural_meta=None
        if self.structural_cursor is not None and self.structural_cursor.active:
            t=self.structural_cursor.next_token(); sug=self.structural_cursor.suggestion
            raw[t]["supports"]["structure"]=max(1,min(65535,sug.score))
            raw[t]["depths"]["structure"]=self.max_order+max(1,sug.semantic_depth)+self.structural_cursor.offset
            raw[t]["provenance"]["structure"]=sug.to_dict() | {"cursor_offset":self.structural_cursor.offset}
            structural_meta=raw[t]["provenance"]["structure"]
        # Pool exists only if all primary domains are empty.
        if not raw:
            pool = self.pack.exact_candidates(self.history, max_order=self.max_order, top_k=self.top_k, allow_root=True)
            for t,c in pool.candidates:
                raw[t]["supports"]["pool"] = c; raw[t]["depths"]["pool"] = 0
        current=self.fabric.snapshot(); out=[]
        for tok,row in raw.items():
            support=sum(int(x) for x in row['supports'].values())
            depth=max([int(x) for x in row['depths'].values()] or [0])
            inter=interact_candidate(current,int(tok),support,depth,self.width,self.temporal_base)
            out.append(DomainInteraction(inter,tuple(sorted(row['supports'])),dict(row['supports']),dict(row['depths']),dict(row['provenance'])))
        return out, {"live":live.to_dict(), "corpus":corpus.to_dict(), "reasoning":reason_meta, "structure":structural_meta}

    def step(self, *, policy: str = 'tri_domain_v1') -> dict:
        step_no=len(self.trace)
        orbit_pre=self.orbit.observe(self.history, step_no)
        if policy == 'tri_domain_v2_structure_escape' and orbit_pre['repeated'] and not (self.reasoning is not None and self.reasoning.active):
            if self.structural_cursor is None or not self.structural_cursor.active:
                q=self.tokenizer.decode(self.history[-48:])
                if self.structural is None:
                    self.structural=StructuralBridge(self.records,self.tokenizer,anchor_len=8)
                sug=self.structural.suggest(q,excluded_nodes=self.structural_nodes_seen)
                if sug is not None:
                    self.structural_nodes_seen.add(sug.node_id); self.structural_cursor=StructuralCursor(sug)
        rows, domain_trace=self._gather()
        if policy == 'frozen_m2_live_first':
            decision=frozen_m2_arbitrate(rows)
        elif policy == 'tri_domain_v1':
            decision=tri_domain_arbitrate(rows, orbit_repeated=bool(orbit_pre['repeated']))
        elif policy == 'tri_domain_v2_structure_escape':
            decision=tri_domain_v2_arbitrate(rows, orbit_repeated=bool(orbit_pre['repeated']))
        else: raise ValueError(f'unknown policy {policy}')
        win=next(r for r in rows if r.token_id==decision.winner_token_id)
        commit=self._commit(win.token_id,win.interaction.best_schedule)
        # A reasoning cursor advances only when its required token actually wins.
        relation_novel=False
        if self.reasoning is not None and self.reasoning.active and win.token_id==self.reasoning.next_token() and 'reasoning' in win.domains:
            proof_id=int((self.reasoning.result.recursive_state or {}).get('semantic_structural_id',0))
            if self.reasoning.offset==0 and proof_id not in self.relation_states_seen:
                relation_novel=True; self.relation_states_seen.add(proof_id)
            self.reasoning.offset += 1
        if self.structural_cursor is not None and self.structural_cursor.active and win.token_id==self.structural_cursor.next_token() and 'structure' in win.domains:
            if self.structural_cursor.offset==0: relation_novel=True
            self.structural_cursor.offset += 1
        w=tuple(self.history[-self.max_order:])
        training_novel = len(w)==self.max_order and self.pack.novel(w)
        prompt_novel = len(w)==self.max_order and w not in self.prompt_windows
        row={"t":step_no,"winner_token_id":win.token_id,"winner_text":self.tokenizer.piece(win.token_id),
             "arbitration":decision.to_dict(),"domains":domain_trace,"physical":commit,"orbit_pre":orbit_pre,
             "novelty":{"training":training_novel,"prompt":prompt_novel,"state":not orbit_pre['repeated'],"relation":relation_novel}}
        self.trace.append(row)
        return row

    def run(self, prompt: str, *, max_new: int = 256, policy: str='tri_domain_v1', reasoning_question: str|None=None) -> M2CPlusRun:
        self.start(prompt,reasoning_question=reasoning_question)
        out=[]
        for _ in range(int(max_new)):
            try: row=self.step(policy=policy)
            except (ValueError, RuntimeError): break
            out.append(int(row['winner_token_id']))
            if self.reasoning is not None and reasoning_question is not None and not self.reasoning.active:
                break
        nov={k:sum(1 for r in self.trace if r['novelty'][k]) for k in ('training','prompt','state','relation')}
        nov['steps']=len(self.trace)
        reasoning=self.reasoning.result.to_dict() if self.reasoning is not None else None
        return M2CPlusRun(prompt,policy,self.tokenizer.decode(out),out,list(self.trace),self.orbit.summary(),nov,reasoning,bitstring(self.fabric.snapshot()))
