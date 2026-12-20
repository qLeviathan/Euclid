from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Iterator
import gzip
import json


@dataclass(frozen=True)
class CorpusRecord:
    record_id: str
    title: str
    text: str
    source: str
    shard_id: str
    metadata: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "record_id": self.record_id,
            "title": self.title,
            "text": self.text,
            "source": self.source,
            "shard_id": self.shard_id,
            "metadata": dict(self.metadata),
        }


def _open_text(path: Path):
    if path.suffix == ".gz":
        return gzip.open(path, "rt", encoding="utf-8")
    return path.open("r", encoding="utf-8")


def iter_json_rows(path: str | Path, *, shard_id: str | None = None, rows_key: str = "rows",
                   text_field: str = "text", id_field: str = "id", title_field: str = "title") -> Iterator[CorpusRecord]:
    p = Path(path)
    with _open_text(p) as f:
        obj = json.load(f)
    rows = obj.get(rows_key, obj) if isinstance(obj, dict) else obj
    if not isinstance(rows, list):
        raise ValueError(f"expected list of rows in {p}")
    sid = shard_id or p.stem
    for i, row in enumerate(rows):
        if not isinstance(row, dict):
            continue
        text = row.get(text_field)
        if not isinstance(text, str) or not text.strip():
            continue
        rid = str(row.get(id_field) or f"{sid}:{i}")
        title = str(row.get(title_field) or rid)
        meta = {k: v for k, v in row.items() if k not in {text_field, id_field, title_field}}
        yield CorpusRecord(rid, title, text, str(p), sid, meta)


def iter_jsonl(path: str | Path, *, shard_id: str | None = None, text_field: str = "text",
               id_field: str = "id", title_field: str = "title") -> Iterator[CorpusRecord]:
    p = Path(path)
    sid = shard_id or p.stem
    with _open_text(p) as f:
        for i, line in enumerate(f):
            if not line.strip():
                continue
            row = json.loads(line)
            text = row.get(text_field)
            if not isinstance(text, str) or not text.strip():
                continue
            rid = str(row.get(id_field) or f"{sid}:{i}")
            title = str(row.get(title_field) or rid)
            meta = {k: v for k, v in row.items() if k not in {text_field, id_field, title_field}}
            yield CorpusRecord(rid, title, text, str(p), sid, meta)


def iter_text_files(paths: Iterable[str | Path], *, root: str | Path | None = None,
                    shard_prefix: str = "local") -> Iterator[CorpusRecord]:
    base = Path(root).resolve() if root is not None else None
    for i, raw in enumerate(paths):
        p = Path(raw)
        if base is not None and not p.is_absolute():
            p = base / p
        text = p.read_text(encoding="utf-8")
        rid = f"{shard_prefix}:{p.name}"
        yield CorpusRecord(rid, p.name, text, str(p), f"{shard_prefix}-{i:04d}", {"path": str(p)})


def load_manifest(path: str | Path, *, root: str | Path | None = None) -> list[CorpusRecord]:
    """Load a reproducible multi-shard corpus manifest.

    Supported entries:
      {"kind":"json", "path":"...", "shard_id":"..."}
      {"kind":"jsonl", "path":"...", "shard_id":"..."}
      {"kind":"text", "path":"...", "shard_id":"...", "record_id":"...", "title":"..."}

    A FineWeb Dataset Viewer fetcher writes JSON shards in exactly this format, so the
    semantic/QA model is independent of whether records came from viewer slices, local
    files, or later full parquet preprocessing.
    """
    mp = Path(path)
    cfg = json.loads(mp.read_text(encoding="utf-8"))
    base = Path(root).resolve() if root is not None else mp.parent.resolve()
    out: list[CorpusRecord] = []
    for n, entry in enumerate(cfg.get("shards", [])):
        kind = entry.get("kind", "json")
        p = Path(entry["path"])
        if not p.is_absolute():
            p = base / p
        sid = str(entry.get("shard_id") or f"shard-{n:04d}")
        if kind == "json":
            out.extend(iter_json_rows(p, shard_id=sid, rows_key=entry.get("rows_key", "rows"),
                                      text_field=entry.get("text_field", "text"),
                                      id_field=entry.get("id_field", "id"),
                                      title_field=entry.get("title_field", "title")))
        elif kind == "jsonl":
            out.extend(iter_jsonl(p, shard_id=sid, text_field=entry.get("text_field", "text"),
                                  id_field=entry.get("id_field", "id"), title_field=entry.get("title_field", "title")))
        elif kind == "text":
            text = p.read_text(encoding="utf-8")
            rid = str(entry.get("record_id") or f"{sid}:{p.name}")
            title = str(entry.get("title") or p.name)
            out.append(CorpusRecord(rid, title, text, str(p), sid, {"path": str(p)}))
        else:
            raise ValueError(f"unsupported shard kind {kind!r}")
    return out
