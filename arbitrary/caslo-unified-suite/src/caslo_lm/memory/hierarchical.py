from __future__ import annotations

from dataclasses import dataclass, field
from collections import deque
from typing import Iterable

from caslo_live.zeckendorf import encode, bitstring


@dataclass(frozen=True)
class FactRecord:
    key: tuple[int, ...]
    value: int
    position: int
    source_node: int


@dataclass
class HierarchyNode:
    node_id: int
    level: int
    start: int
    end: int
    children: tuple[int, ...]
    facts: dict[tuple[int, ...], FactRecord] = field(default_factory=dict)
    parent_id: int | None = None

    @property
    def token_count(self) -> int:
        return self.end - self.start

    @property
    def address(self) -> tuple[int, ...]:
        return encode(self.node_id + 1)


@dataclass(frozen=True)
class HierarchicalLookup:
    key: tuple[int, ...]
    found: bool
    value: int | None
    source_position: int | None
    distance: int | None
    touched_nodes: tuple[int, ...]
    touched_levels: tuple[int, ...]
    active_roots: int

    def to_dict(self) -> dict:
        return {
            "key": list(self.key),
            "found": self.found,
            "value": self.value,
            "source_position": self.source_position,
            "distance": self.distance,
            "touched_nodes": list(self.touched_nodes),
            "touched_levels": list(self.touched_levels),
            "active_roots": self.active_roots,
        }


class HierarchicalContext:
    """Streaming hierarchical context with sparse associative summaries.

    The structure is an LSM/tree-style context fold.  Tokens first enter a small live
    block.  Completed blocks become level-0 nodes.  `fanout` adjacent nodes are folded
    into the next level, recursively.  Only sparse learned/contextual relations are
    promoted in the summary; the full token stream belongs in the append-only trace.

    This gives an active context representation of O(fanout * log(context)) nodes while
    preserving exact source positions for promoted relations.
    """

    def __init__(self, block_size: int = 256, fanout: int = 16, local_tail: int = 32):
        if block_size < 4 or fanout < 2:
            raise ValueError("block_size >=4 and fanout >=2 required")
        self.block_size = int(block_size)
        self.fanout = int(fanout)
        self.local_tail = deque(maxlen=int(local_tail))
        self.total_tokens = 0
        self._buffer_start = 0
        self._buffer_count = 0
        self._buffer_facts: dict[tuple[int, ...], FactRecord] = {}
        self._pending: list[list[int]] = []
        self.nodes: dict[int, HierarchyNode] = {}
        self.next_id = 1
        self.fact_count = 0
        self._last_leaf_id: int | None = None

    def _ensure_level(self, level: int) -> None:
        while len(self._pending) <= level:
            self._pending.append([])

    def _new_node(self, level: int, start: int, end: int, children: tuple[int, ...], facts: dict[tuple[int, ...], FactRecord]) -> int:
        nid = self.next_id
        self.next_id += 1
        # Rewrite source_node only for facts first materialized in the live block.
        fixed: dict[tuple[int, ...], FactRecord] = {}
        for key, rec in facts.items():
            fixed[key] = rec if rec.source_node else FactRecord(rec.key, rec.value, rec.position, nid)
        self.nodes[nid] = HierarchyNode(nid, level, start, end, children, fixed)
        return nid

    @staticmethod
    def _merge_facts(nodes: list[HierarchyNode]) -> dict[tuple[int, ...], FactRecord]:
        out: dict[tuple[int, ...], FactRecord] = {}
        for n in nodes:
            for key, rec in n.facts.items():
                prev = out.get(key)
                if prev is None or rec.position >= prev.position:
                    out[key] = rec
        return out

    def _push_node(self, node_id: int, level: int) -> None:
        self._ensure_level(level)
        self._pending[level].append(node_id)
        if len(self._pending[level]) >= self.fanout:
            ids = tuple(self._pending[level][: self.fanout])
            del self._pending[level][: self.fanout]
            children = [self.nodes[i] for i in ids]
            parent = self._new_node(
                level + 1,
                children[0].start,
                children[-1].end,
                ids,
                self._merge_facts(children),
            )
            for child in children:
                child.parent_id = parent
            self._push_node(parent, level + 1)

    def _flush_block(self) -> None:
        if self._buffer_count == 0:
            return
        nid = self._new_node(
            0,
            self._buffer_start,
            self._buffer_start + self._buffer_count,
            (),
            dict(self._buffer_facts),
        )
        self._last_leaf_id = nid
        self._push_node(nid, 0)
        self._buffer_start += self._buffer_count
        self._buffer_count = 0
        self._buffer_facts.clear()

    def observe_token(self, token: int) -> None:
        self.local_tail.append(int(token))
        self.total_tokens += 1
        self._buffer_count += 1
        if self._buffer_count >= self.block_size:
            self._flush_block()

    def observe(self, tokens: Iterable[int]) -> None:
        for token in tokens:
            self.observe_token(int(token))

    def add_fact(self, key: Iterable[int], value: int, *, position: int | None = None) -> None:
        k = tuple(int(x) for x in key)
        if not k:
            raise ValueError("fact key cannot be empty")
        pos = self.total_tokens if position is None else int(position)
        rec = FactRecord(k, int(value), pos, 0)
        if pos >= self._buffer_start:
            self._buffer_facts[k] = rec
        elif self._last_leaf_id is not None:
            leaf = self.nodes[self._last_leaf_id]
            if not (leaf.start <= pos < leaf.end):
                raise ValueError("late fact falls outside most recent leaf; register facts as they are observed")
            rec = FactRecord(k, int(value), pos, leaf.node_id)
            node = leaf
            while node is not None:
                prev = node.facts.get(k)
                if prev is None or rec.position >= prev.position:
                    node.facts[k] = rec
                node = self.nodes.get(node.parent_id) if node.parent_id is not None else None
        else:
            raise ValueError("fact position predates live buffer without a completed leaf")
        self.fact_count += 1

    def active_node_ids(self) -> tuple[int, ...]:
        ids: list[int] = []
        for level in range(len(self._pending) - 1, -1, -1):
            ids.extend(self._pending[level])
        return tuple(ids)

    def active_summary_count(self) -> int:
        return sum(len(x) for x in self._pending) + (1 if self._buffer_count else 0)

    def lookup(self, key: Iterable[int]) -> HierarchicalLookup:
        k = tuple(int(x) for x in key)
        touched_nodes: list[int] = []
        touched_levels: list[int] = []

        # Newest live block first.
        rec = self._buffer_facts.get(k)
        if rec is not None:
            return HierarchicalLookup(k, True, rec.value, rec.position,
                                      self.total_tokens - rec.position,
                                      tuple(touched_nodes), tuple(touched_levels), self.active_summary_count())

        # Pending roots partition all completed history.  Search newest ranges first.
        roots: list[HierarchyNode] = []
        for ids in self._pending:
            roots.extend(self.nodes[i] for i in ids)
        roots.sort(key=lambda n: n.end, reverse=True)
        for n in roots:
            touched_nodes.append(n.node_id)
            touched_levels.append(n.level)
            rec = n.facts.get(k)
            if rec is not None:
                return HierarchicalLookup(k, True, rec.value, rec.position,
                                          self.total_tokens - rec.position,
                                          tuple(touched_nodes), tuple(touched_levels), self.active_summary_count())
        return HierarchicalLookup(k, False, None, None, None,
                                  tuple(touched_nodes), tuple(touched_levels), self.active_summary_count())

    def stats(self) -> dict:
        roots = self.active_node_ids()
        max_level = max((n.level for n in self.nodes.values()), default=0)
        return {
            "tokens": self.total_tokens,
            "block_size": self.block_size,
            "fanout": self.fanout,
            "nodes": len(self.nodes),
            "max_level": max_level,
            "active_roots": self.active_summary_count(),
            "pending_by_level": [len(x) for x in self._pending],
            "fact_observations": self.fact_count,
            "root_addresses": [bitstring(self.nodes[i].address) for i in roots[:32]],
            "live_block_tokens": self._buffer_count,
        }
