from __future__ import annotations

"""Memory-mappable typed-relation snapshot.

This is the low-latency persistence form for the structural/reasoning domain.  It stores
integer columns and sorted numeric indexes in .npy files, with one deduplicated UTF-8
string table.  The corpus does not need to be re-parsed and source-specific extraction
rules do not run at serving startup.
"""

from pathlib import Path
import json
import re
from typing import Iterable

import numpy as np

from .typed_relations import TypedRelation, TypedRelationGraph


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s.strip().lower().strip(" .,:;!?\"'()[]{}"))


class CompiledRelationStore:
    FIELDS = ("subject", "predicate", "object", "subject_type", "object_type", "record_id", "shard_id", "evidence")

    def __init__(self, directory: str | Path):
        self.directory = Path(directory)
        self.strings = json.loads((self.directory / "strings.json").read_text(encoding="utf-8"))
        # One startup dictionary; requests never rebuild the relation graph.
        self.string_to_id = {_norm(x): i for i, x in enumerate(self.strings)}
        self.columns = {f: np.load(self.directory / f"{f}.npy", mmap_mode="r") for f in self.FIELDS}
        self.relation_ids = np.load(self.directory / "relation_id.npy", mmap_mode="r")
        self._orders = {k: np.load(self.directory / f"{k}_order.npy", mmap_mode="r") for k in ("subject", "predicate", "object")}
        self._sorted = {k: np.load(self.directory / f"{k}_sorted_ids.npy", mmap_mode="r") for k in ("subject", "predicate", "object")}
        self._meta = json.loads((self.directory / "manifest.json").read_text(encoding="utf-8"))

    @classmethod
    def save_graph(cls, graph: TypedRelationGraph, directory: str | Path) -> dict:
        d = Path(directory); d.mkdir(parents=True, exist_ok=True)
        table: list[str] = []
        index: dict[str, int] = {}
        def sid(x: str) -> int:
            if x not in index:
                index[x] = len(table); table.append(x)
            return index[x]
        cols = {f: [] for f in cls.FIELDS}
        rids = []
        for r in graph.relations:
            for f in cls.FIELDS:
                cols[f].append(sid(str(getattr(r, f))))
            rids.append(int(r.relation_id))
        (d / "strings.json").write_text(json.dumps(table, ensure_ascii=False), encoding="utf-8")
        for f, vals in cols.items():
            np.save(d / f"{f}.npy", np.asarray(vals, dtype=np.uint32), allow_pickle=False)
        np.save(d / "relation_id.npy", np.asarray(rids, dtype=np.uint64), allow_pickle=False)
        for key in ("subject", "predicate", "object"):
            arr = np.asarray(cols[key], dtype=np.uint32)
            order = np.argsort(arr, kind="stable")
            np.save(d / f"{key}_order.npy", order.astype(np.uint32), allow_pickle=False)
            np.save(d / f"{key}_sorted_ids.npy", arr[order], allow_pickle=False)
        meta = {"format": "caslo-relation-store-v1", "relations": len(rids), "strings": len(table), "stats": graph.stats()}
        (d / "manifest.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
        return meta

    def __len__(self) -> int:
        return int(len(self.relation_ids))

    @property
    def relations(self):
        return _RelationSequence(self)

    def _relation(self, i: int) -> TypedRelation:
        kw = {f: self.strings[int(self.columns[f][i])] for f in self.FIELDS}
        rid = int(self.relation_ids[i])
        from caslo_live.zeckendorf import bitstring, encode
        return TypedRelation(**kw, relation_id=rid, state_bits=bitstring(encode(rid)))

    def _matching(self, key: str, value: str) -> np.ndarray:
        wanted = self.string_to_id.get(_norm(value))
        if wanted is None:
            # The string table contains original forms; resolve normalized aliases once.
            candidates = [i for i, x in enumerate(self.strings) if _norm(x) == _norm(value)]
            if not candidates:
                return np.empty(0, dtype=np.uint32)
            wanted = candidates[0]
            self.string_to_id[_norm(value)] = wanted
        sorted_ids = self._sorted[key]
        a = int(np.searchsorted(sorted_ids, wanted, side="left"))
        b = int(np.searchsorted(sorted_ids, wanted, side="right"))
        return np.asarray(self._orders[key][a:b], dtype=np.uint32)

    def find(self, *, subject: str | None = None, predicate: str | None = None, object: str | None = None) -> list[TypedRelation]:
        rows = None
        for key, val in (("subject", subject), ("predicate", predicate), ("object", object)):
            if val is None:
                continue
            cur = self._matching(key, val)
            rows = cur if rows is None else np.intersect1d(rows, cur, assume_unique=False)
            if len(rows) == 0:
                return []
        if rows is None:
            rows = np.arange(len(self), dtype=np.uint32)
        return [self._relation(int(i)) for i in sorted(int(x) for x in rows.tolist())]

    def outgoing(self, subject: str, predicate: str | None = None) -> list[TypedRelation]:
        return self.find(subject=subject, predicate=predicate)

    def stats(self) -> dict:
        return dict(self._meta.get("stats", {})) | {"compiled_relations": len(self), "compiled_strings": len(self.strings)}


class _RelationSequence:
    def __init__(self, store: CompiledRelationStore): self.store = store
    def __len__(self): return len(self.store)
    def __getitem__(self, i):
        if isinstance(i, slice):
            return [self.store._relation(j) for j in range(*i.indices(len(self)))]
        return self.store._relation(int(i))
    def __iter__(self):
        for i in range(len(self)): yield self.store._relation(i)
