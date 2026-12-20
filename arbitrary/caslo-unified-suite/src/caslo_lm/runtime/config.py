from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
from typing import Any

DEFAULT_CONFIG: dict[str, Any] = {
    "project": {
        "name": "caslo-monolith",
        "model_dir": "models/caslo_default",
    },
    "corpus": {
        "sources": [
            {"kind": "manifest", "path": "data/fineweb_runtime84_manifest.json"}
        ],
        "max_records": None,
        "max_source_tokens": None,
        "shuffle": False,
    },
    "tokenizer": {
        "method": "lexical",
        "freeze_after_build": False,
    },
    "context": {
        "max_context_tokens": 131072,
        "live_order": 8,
        "hierarchy_block_size": 256,
        "hierarchy_fanout": 16,
    },
    "reasoning": {
        "enabled": True,
        "mode": "typed_recursive",
        "max_proof_depth": 64,
        "max_math_steps": 4096,
        "math_transition_mode": "zeck_chunk",
        "physicalize_intermediate": True,
        "programs": "data/multistep_math_programs.json",
    },
    "generation": {
        "policy": "tri_domain_v2_structure_escape",
        "max_new_tokens": 256,
        "top_k": 16,
        "fabric_width": 64,
        "temporal_base": 8,
    },
    "storage": {
        "bundle_dir": "models/caslo_default",
        "mmap": True,
        "prewarm": "metadata",
        "save_relation_store": True,
    },
    "serving": {
        "transport": "unix",
        "unix_socket": "/tmp/caslo.sock",
        "http_host": "127.0.0.1",
        "http_port": 8765,
    },
    "fpga": {
        "enabled": False,
        "role": "canonicalize_and_schedule",
        "transport": "udp_rgmii",
        "candidate_batch": 32,
        "trace_mode": "winner_plus_crc",
        "hot_bram_policy": "live_overlay_and_candidate_fifo",
    },
}


def _deep_merge(base: dict, update: dict) -> dict:
    out = deepcopy(base)
    for k, v in update.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = deepcopy(v)
    return out


def _parse_scalar(text: str) -> Any:
    z = text.strip()
    if z.lower() in {"true", "false"}:
        return z.lower() == "true"
    if z.lower() in {"null", "none"}:
        return None
    try:
        return json.loads(z)
    except Exception:
        return z


def apply_overrides(cfg: dict, overrides: list[str] | None) -> dict:
    out = deepcopy(cfg)
    for item in overrides or []:
        if "=" not in item:
            raise ValueError(f"override must be dotted.path=value, got {item!r}")
        path, raw = item.split("=", 1)
        keys = [x for x in path.split(".") if x]
        if not keys:
            raise ValueError(f"invalid override {item!r}")
        cur = out
        for key in keys[:-1]:
            nxt = cur.get(key)
            if not isinstance(nxt, dict):
                nxt = {}
                cur[key] = nxt
            cur = nxt
        cur[keys[-1]] = _parse_scalar(raw)
    return out


def load_config(path: str | Path | None = None, *, overrides: list[str] | None = None) -> dict:
    cfg = deepcopy(DEFAULT_CONFIG)
    if path:
        p = Path(path)
        raw = json.loads(p.read_text(encoding="utf-8"))
        cfg = _deep_merge(cfg, raw)
    cfg = apply_overrides(cfg, overrides)
    validate_config(cfg)
    return cfg


def validate_config(cfg: dict) -> None:
    tok = cfg["tokenizer"]["method"]
    if tok not in {"lexical", "byte"}:
        raise ValueError(f"tokenizer.method must be lexical or byte, got {tok!r}")
    if int(cfg["context"]["live_order"]) < 1:
        raise ValueError("context.live_order must be >= 1")
    if int(cfg["generation"]["fabric_width"]) < 16:
        raise ValueError("generation.fabric_width must be >= 16")
    if int(cfg["reasoning"]["max_math_steps"]) < 1:
        raise ValueError("reasoning.max_math_steps must be >= 1")
    if cfg["reasoning"].get("math_transition_mode") not in {"unit", "zeck_chunk"}:
        raise ValueError("reasoning.math_transition_mode must be unit or zeck_chunk")
    if not isinstance(cfg["corpus"].get("sources"), list) or not cfg["corpus"]["sources"]:
        raise ValueError("corpus.sources must contain at least one source")


def save_resolved_config(cfg: dict, path: str | Path) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
