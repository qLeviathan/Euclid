from __future__ import annotations

"""Sealed CASLO model bundle for low-latency serving.

The bundle stores already-compiled, memory-mappable inference artifacts.  It does not
rebuild FM indexes or typed relations on request.  Source text remains authoritative in
external corpus shards; source records may be re-opened once at server startup only when
free-generation hierarchy traversal is requested.
"""

from dataclasses import dataclass
import json
from pathlib import Path
import time

import numpy as np

from caslo_lm.corpus.omni import load_sources
from caslo_lm.corpus.tokenizer import make_tokenizer
from caslo_lm.corpus.shards import CorpusRecord
from caslo_lm.memory.fm_pack import CorpusPack
from caslo_lm.qa.typed_relations import build_typed_relation_graph
from caslo_lm.qa.relation_store import CompiledRelationStore
from caslo_lm.qa.multistep_math import MultiStepMathReasoner
from caslo_lm.generation.m2cplus import M2CPlusModel
from .config import save_resolved_config


def _truncate_records(records: list[CorpusRecord], tokenizer, max_tokens: int | None) -> list[CorpusRecord]:
    if max_tokens is None:
        return records
    remain = int(max_tokens); out=[]
    for r in records:
        if remain <= 0: break
        ids = tokenizer.encode(r.text)
        if len(ids) <= remain:
            out.append(r); remain -= len(ids); continue
        cut = tokenizer.decode(ids[:remain])
        out.append(CorpusRecord(r.record_id, r.title, cut, r.source, r.shard_id, dict(r.metadata) | {"truncated": True}))
        remain = 0
    return out


@dataclass
class LoadedBundle:
    root: Path
    config: dict
    pack: CorpusPack
    relations: CompiledRelationStore
    records: list[CorpusRecord]
    load_seconds: float

    def make_generator(self, *, load_structure: bool = True) -> M2CPlusModel:
        g = self.config["generation"]; c = self.config["context"]
        recs = self.records if load_structure else list(self.pack.records)
        return M2CPlusModel(recs, pack=self.pack, width=int(g["fabric_width"]), temporal_base=int(g["temporal_base"]),
                            max_order=int(c["live_order"]), top_k=int(g["top_k"]), relation_graph=self.relations)

    def make_math_reasoner(self) -> MultiStepMathReasoner:
        r = self.config["reasoning"]; g = self.config["generation"]
        return MultiStepMathReasoner(self.relations, self.pack.tokenizer,
            width=max(128, int(g["fabric_width"])), temporal_base=int(g["temporal_base"]),
            max_steps=int(r["max_math_steps"]), transition_mode=str(r["math_transition_mode"]))

    def stats(self) -> dict:
        return {"bundle": str(self.root), "load_seconds": self.load_seconds,
                "pack": self.pack.stats(), "relations": self.relations.stats(),
                "source_records_loaded": len(self.records)}


def compile_bundle(cfg: dict, *, root: str | Path = ".", output: str | Path | None = None) -> dict:
    base = Path(root).resolve(); t0=time.perf_counter()
    records = load_sources(cfg["corpus"]["sources"], root=base, max_records=cfg["corpus"].get("max_records"))
    tokenizer = make_tokenizer(cfg["tokenizer"]["method"])
    tokenizer.fit([r.text for r in records] + [r.title for r in records])
    records = _truncate_records(records, tokenizer, cfg["corpus"].get("max_source_tokens"))
    if cfg["tokenizer"].get("freeze_after_build"):
        tokenizer.freeze()
    pack_t0=time.perf_counter(); pack=CorpusPack.build(records, tokenizer=tokenizer); pack_seconds=time.perf_counter()-pack_t0
    rel_t0=time.perf_counter(); graph=build_typed_relation_graph(records); rel_seconds=time.perf_counter()-rel_t0
    out = Path(output or cfg["storage"].get("bundle_dir") or cfg["project"]["model_dir"])
    if not out.is_absolute(): out=base/out
    out.mkdir(parents=True,exist_ok=True)
    pack.save(out/"corpus_pack")
    rel_meta=CompiledRelationStore.save_graph(graph,out/"relations")
    save_resolved_config(cfg,out/"config.resolved.json")
    programs_path = cfg.get("reasoning",{}).get("programs")
    if programs_path:
        pp=Path(programs_path); pp=pp if pp.is_absolute() else base/pp
        if pp.exists():
            (out/"reasoning_programs.json").write_text(pp.read_text(encoding="utf-8"),encoding="utf-8")
    manifest={
        "format":"caslo-monolith-bundle-v1",
        "records":len(records), "shards":len({r.shard_id for r in records}),
        "tokenizer":cfg["tokenizer"]["method"], "pack_stats":pack.stats(), "relation_stats":graph.stats(),
        "compile_seconds":{"pack":pack_seconds,"relations":rel_seconds,"total":time.perf_counter()-t0},
        "source_text_embedded":False,
        "serving_contract":"mmap compiled pack + compiled relation store; keep process resident",
    }
    (out/"model.json").write_text(json.dumps(manifest,indent=2,ensure_ascii=False),encoding="utf-8")
    return manifest | {"bundle_dir":str(out),"relation_store":rel_meta}


def _prewarm(pack: CorpusPack, relations: CompiledRelationStore, mode: str) -> None:
    mode=str(mode or "none")
    if mode in {"none","off"}: return
    # Metadata mode deliberately touches only tiny structures.
    _ = pack.docsep + len(relations.strings) + len(pack.tokenizer.id_to_token)
    if mode not in {"hot","all"}: return
    # Touch one element per ~4KB page. This asks the OS page cache to fault in hot mmap
    # structures before the first user request without copying them into Python objects.
    for arr in (pack.tape, pack.forward.bwt, pack.reverse.bwt, pack.forward.sa, pack.reverse.sa):
        if len(arr):
            stride=max(1,4096//max(1,int(arr.dtype.itemsize)))
            _ = int(np.asarray(arr[::stride],dtype=np.uint64).sum(dtype=np.uint64))


def load_bundle(directory: str | Path, *, load_source_records: bool = True, prewarm: str | None = None) -> LoadedBundle:
    root=Path(directory).resolve(); t0=time.perf_counter()
    cfg=json.loads((root/"config.resolved.json").read_text(encoding="utf-8"))
    pack=CorpusPack.load(root/"corpus_pack")
    relations=CompiledRelationStore(root/"relations")
    records=[]
    if load_source_records:
        try:
            records=load_sources(cfg["corpus"]["sources"],root=Path.cwd(),max_records=cfg["corpus"].get("max_records"))
        except Exception:
            # Exact corpus + typed QA still work; only hierarchy traversal requiring source
            # text is unavailable until source shards are mounted.
            records=[]
    _prewarm(pack,relations,prewarm or cfg["storage"].get("prewarm","metadata"))
    return LoadedBundle(root,cfg,pack,relations,records,time.perf_counter()-t0)
