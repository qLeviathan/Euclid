from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Iterable, Any

from caslo_live.canonicalizer import Canonicalizer, state_hash32
from caslo_live.zeckendorf import encode, bitstring, fib_table
from caslo_lm.corpus.natural import ExactLexicalTokenizer, PreparedDocument
from caslo_lm.memory.natural_hierarchy import NaturalHierarchyMemory, NaturalLookup
from caslo_lm.memory.compact_ngram import CompactNGramMemory
from caslo_lm.memory.semantic_retrieve import StructuralSemanticIndex, SemanticLookup
from .interact import interact_candidate
from .resolve import resolve


@dataclass
class RecallCursor:
    lookup: Any
    sequence: tuple[int, ...]
    offset: int
    base_depth: int = 0
    semantic_support: int = 1


class NaturalHierarchicalCASLOModel:
    """Natural-language CASLO demo model with explicit semantic/physical separation.

    - NaturalHierarchyMemory owns document/paragraph/sentence provenance and distant recall.
    - CompactNGramMemory provides competing local candidates only; it is not the long-context mechanism.
    - The canonical Fibonacci fabric owns the physical landing state.
    - Every generated token is evaluated under all legal schedules and committed through the evidence engine.
    """

    def __init__(self, tokenizer: ExactLexicalTokenizer,
                 hierarchy: NaturalHierarchyMemory,
                 local_memory: CompactNGramMemory,
                 *, width: int = 2048, temporal_base: int = 32, tail_len: int = 64):
        self.tokenizer = tokenizer
        self.hierarchy = hierarchy
        self.local_memory = local_memory
        self.width = int(width)
        self.temporal_base = int(temporal_base)
        self.tail = deque(maxlen=int(tail_len))
        self.fabric = Canonicalizer(self.width)
        self._fib = fib_table(self.width)
        self._weight_cache: dict[int, int] = {}
        self._doc_weight_cache: dict[str, int] = {}
        self.total_physical_value = 0
        self.context_tokens = 0
        self.recall: RecallCursor | None = None
        self.trace: list[dict] = []

    def _positions(self, token_id: int) -> list[int]:
        return [self.temporal_base + i for i, b in enumerate(encode(int(token_id) + 1)) if b]

    def _weight(self, token_id: int) -> int:
        tid = int(token_id)
        w = self._weight_cache.get(tid)
        if w is None:
            w = sum(self._fib[p] for p in self._positions(tid))
            self._weight_cache[tid] = w
        return w

    def _document_weight(self, doc: PreparedDocument) -> int:
        key = doc.template_id
        w = self._doc_weight_cache.get(key)
        if w is None:
            w = sum(self._weight(t) for t in doc.token_ids)
            self._doc_weight_cache[key] = w
        return w

    def observe_document(self, doc: PreparedDocument) -> None:
        self.hierarchy.observe_document(doc)
        self.total_physical_value += self._document_weight(doc)
        self.context_tokens += doc.token_count
        self.tail.extend(doc.token_ids[-self.tail.maxlen:])

    def append_prompt(self, text: str) -> tuple[int, ...]:
        ids = tuple(self.tokenizer.encode(text))
        for t in ids:
            self.total_physical_value += self._weight(t)
        self.context_tokens += len(ids)
        self.tail.extend(ids)
        state = encode(self.total_physical_value)
        if len(state) >= self.width - 4:
            raise ValueError("physical landing exceeds configured fabric width")
        self.fabric.load(state)
        return ids

    def finalize_context(self) -> None:
        state = encode(self.total_physical_value)
        if len(state) >= self.width - 4:
            raise ValueError("physical landing exceeds configured fabric width")
        self.fabric.load(state)

    def activate_recall(self, prompt_tokens: Iterable[int], *, prefer=("paragraph", "sentence")) -> NaturalLookup:
        ids = tuple(int(x) for x in prompt_tokens)
        lookup = self.hierarchy.lookup_anchor(ids, prefer=prefer)
        if not lookup.found or lookup.node_id is None:
            self.recall = None
            return lookup
        seq = self.hierarchy.record_tokens(lookup.node_id)
        anchor = seq[: self.hierarchy.anchor_len]
        if ids[-self.hierarchy.anchor_len:] != anchor:
            raise AssertionError("lookup anchor and record prefix disagree")
        self.recall = RecallCursor(lookup, seq, self.hierarchy.anchor_len, self.hierarchy.anchor_len, 1)
        return lookup

    def activate_semantic_recall(self, query_text: str, index: StructuralSemanticIndex):
        lookup, ranked = index.retrieve(query_text)
        if not lookup.found:
            self.recall = None
            return lookup, ranked
        seq = index.continuation_after_match(lookup)
        if not seq:
            self.recall = None
            return lookup, ranked
        # Support is integer evidence, not probability/logit. Keep it bounded so depth remains primary.
        sem_support = max(1, min(65535, lookup.score))
        self.recall = RecallCursor(lookup, seq, 0, max(1, lookup.semantic_depth), sem_support)
        return lookup, ranked

    def _run_schedule_trace(self, current_state, token_id: int, schedule: str) -> dict:
        positions = self._positions(token_id)
        groups = [positions] if schedule == "simultaneous" else [[p] for p in sorted(positions, reverse=(schedule == "high_to_low"))]
        c = Canonicalizer(self.width)
        c.load(current_state)
        events = []
        rules = cycles = 0
        touched = set()
        for g in groups:
            if not g:
                continue
            r = c.inject_positions(g) if len(g) > 1 else c.inject(g[0], 1)
            events.extend(e.to_dict() for e in r.events)
            rules += r.rules
            cycles += r.cycles
            touched.update(r.touched)
        return {
            "schedule": schedule,
            "positions": positions,
            "events": events,
            "rules": rules,
            "cycles": cycles,
            "touched_positions": sorted(touched),
            "final_state": bitstring(c.snapshot()),
        }

    def _commit(self, token_id: int, schedule: str) -> dict:
        before = self.fabric.snapshot()
        positions = self._positions(token_id)
        groups = [positions] if schedule == "simultaneous" else [[p] for p in sorted(positions, reverse=(schedule == "high_to_low"))]
        events = []
        rules = cycles = 0
        touched = set()
        for g in groups:
            if not g:
                continue
            r = self.fabric.inject_positions(g) if len(g) > 1 else self.fabric.inject(g[0], 1)
            events.extend(e.to_dict() for e in r.events)
            rules += r.rules
            cycles += r.cycles
            touched.update(r.touched)
        self.total_physical_value += self._weight(token_id)
        self.context_tokens += 1
        self.tail.append(int(token_id))
        return {
            "token_id": int(token_id),
            "token_text": self.tokenizer.piece(token_id),
            "schedule": schedule,
            "positions": positions,
            "before": bitstring(before),
            "after": bitstring(self.fabric.snapshot()),
            "state_hash32": state_hash32(self.fabric.snapshot()),
            "metrics": {"rules": rules, "cycles": cycles, "touched": len(touched)},
            "events": events,
        }

    def generate_step(self, *, local_top_k: int = 3, capture_cascades: bool = False):
        local = self.local_memory.retrieve(self.tail, top_k=local_top_k)
        merged: dict[int, tuple[int, int, str]] = {}
        for c in local.candidates:
            merged[c.token_id] = (c.support, local.depth, "local")

        hierarchy_expected = None
        hierarchy_record = None
        if self.recall is not None and self.recall.offset < len(self.recall.sequence):
            hierarchy_expected = self.recall.sequence[self.recall.offset]
            structural_depth = self.recall.base_depth + self.recall.offset
            support = merged.get(hierarchy_expected, (0, 0, ""))[0]
            support = max(support, self.recall.semantic_support)
            merged[hierarchy_expected] = (max(1, support), structural_depth, "hierarchy")
            lk = self.recall.lookup.to_dict()
            lk["source_distance_at_generation"] = self.context_tokens - int(self.recall.lookup.source_position or 0)
            lk["cursor_offset"] = self.recall.offset
            lk["record_tokens"] = len(self.recall.sequence)
            hierarchy_record = lk

        if not merged:
            raise RuntimeError("no continuation candidates")

        current = self.fabric.snapshot()
        interactions = []
        candidate_sources = {}
        for tok, (support, depth, source) in merged.items():
            interactions.append(interact_candidate(current, tok, support, depth, self.width, self.temporal_base))
            candidate_sources[int(tok)] = source
        winner = resolve(interactions)

        cascades = None
        if capture_cascades:
            cascades = []
            for x in sorted(interactions, key=lambda z: (-z.context_depth, -z.support, z.activity_proxy))[:4]:
                row = self._run_schedule_trace(current, x.token_id, x.best_schedule)
                row.update({
                    "token_id": x.token_id,
                    "token_text": self.tokenizer.piece(x.token_id),
                    "support": x.support,
                    "context_depth": x.context_depth,
                    "source": candidate_sources[x.token_id],
                    "activity_proxy": x.activity_proxy,
                })
                cascades.append(row)

        commit = self._commit(winner.token_id, winner.best_schedule)
        hierarchy_followed = hierarchy_expected is not None and winner.token_id == hierarchy_expected
        if self.recall is not None:
            if hierarchy_followed:
                self.recall.offset += 1
                if self.recall.offset >= len(self.recall.sequence):
                    self.recall = None
            elif hierarchy_expected is not None:
                self.recall = None

        rec = {
            "step": self.context_tokens,
            "retrieval": {
                "local": local.to_dict(),
                "hierarchy": hierarchy_record,
                "hierarchy_expected_token": hierarchy_expected,
                "hierarchy_followed": hierarchy_followed,
            },
            "candidates": [dict(x.to_dict(), token_text=self.tokenizer.piece(x.token_id), source=candidate_sources[x.token_id]) for x in interactions],
            "winner": dict(winner.to_dict(), token_text=self.tokenizer.piece(winner.token_id), source=candidate_sources[winner.token_id]),
            "commit": commit,
            "cascade_candidates": cascades,
        }
        self.trace.append(rec)
        return winner.token_id, rec

    def generate(self, max_new_tokens: int = 64, *, capture_first: int = 1) -> tuple[list[int], list[dict]]:
        out = []
        records = []
        for i in range(int(max_new_tokens)):
            tok, rec = self.generate_step(capture_cascades=i < int(capture_first))
            out.append(tok)
            records.append(rec)
            if self.recall is None:
                # Continue one step beyond a completed record only if caller asks via generate_step directly.
                break
        return out, records
