from __future__ import annotations

"""Generic corpus ingestion adapters for the CASLO monolithic controller.

The authoritative internal record is CorpusRecord.  FineWeb is the default source, but
local text/JSON/JSONL/directories and optional Hugging Face datasets all compile to the
same record contract before tokenization or memory construction begins.
"""

from pathlib import Path
from typing import Iterable, Iterator
import json

from .shards import CorpusRecord, iter_json_rows, iter_jsonl, load_manifest


def _resolve(root: Path, raw: str | Path) -> Path:
    p = Path(raw)
    return p if p.is_absolute() else root / p


def _directory_records(path: Path, *, shard_prefix: str, glob: str = "**/*") -> Iterator[CorpusRecord]:
    allowed = {".txt", ".md", ".rst", ".html", ".htm"}
    n = 0
    for p in sorted(path.glob(glob)):
        if not p.is_file() or p.suffix.lower() not in allowed:
            continue
        try:
            text = p.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        if not text.strip():
            continue
        rid = f"{shard_prefix}:{p.relative_to(path).as_posix()}"
        yield CorpusRecord(rid, p.stem, text, str(p), f"{shard_prefix}-{n:06d}", {"path": str(p)})
        n += 1


def _inline_records(source: dict, *, shard_id: str) -> Iterator[CorpusRecord]:
    for i, row in enumerate(source.get("records", [])):
        if isinstance(row, str):
            yield CorpusRecord(f"{shard_id}:{i}", f"inline-{i}", row, "inline", shard_id, {})
        elif isinstance(row, dict) and isinstance(row.get("text"), str):
            rid = str(row.get("record_id") or row.get("id") or f"{shard_id}:{i}")
            title = str(row.get("title") or rid)
            meta = {k: v for k, v in row.items() if k not in {"text", "record_id", "id", "title"}}
            yield CorpusRecord(rid, title, row["text"], "inline", shard_id, meta)


def _hf_records(source: dict) -> Iterator[CorpusRecord]:
    """Optional generic Hugging Face streaming adapter.

    The core package deliberately does not depend on datasets.  If installed, any text
    dataset can be streamed by naming dataset/config/split/text_field.  This is the route
    for FineWeb, Dolma, C4, Wikipedia-derived datasets, domain corpora, etc.
    """
    try:
        from datasets import load_dataset  # type: ignore
    except Exception as exc:  # pragma: no cover - environment dependent
        raise RuntimeError("Hugging Face source requires optional package 'datasets'") from exc
    name = source["dataset"]
    config = source.get("config")
    split = source.get("split", "train")
    text_field = source.get("text_field", "text")
    title_field = source.get("title_field")
    id_field = source.get("id_field")
    shard = str(source.get("shard_id") or f"hf:{name}:{config or 'default'}:{split}")
    limit = source.get("max_records")
    ds = load_dataset(name, config, split=split, streaming=bool(source.get("streaming", True)))
    for i, row in enumerate(ds):
        if limit is not None and i >= int(limit):
            break
        text = row.get(text_field)
        if not isinstance(text, str) or not text.strip():
            continue
        rid = str(row.get(id_field) if id_field and row.get(id_field) is not None else f"{shard}:{i}")
        title = str(row.get(title_field) if title_field and row.get(title_field) is not None else rid)
        meta = {k: v for k, v in dict(row).items() if k not in {text_field, title_field, id_field}}
        yield CorpusRecord(rid, title, text, f"hf://{name}/{config or 'default'}/{split}", shard, meta)


def iter_source(source: dict, *, root: str | Path = ".") -> Iterator[CorpusRecord]:
    base = Path(root).resolve()
    kind = str(source.get("kind", "manifest")).lower()
    sid = str(source.get("shard_id") or kind)
    if kind == "manifest":
        path = _resolve(base, source["path"])
        yield from load_manifest(path)
    elif kind == "json":
        path = _resolve(base, source["path"])
        yield from iter_json_rows(path, shard_id=sid, rows_key=source.get("rows_key", "rows"),
                                  text_field=source.get("text_field", "text"), id_field=source.get("id_field", "id"),
                                  title_field=source.get("title_field", "title"))
    elif kind == "jsonl":
        path = _resolve(base, source["path"])
        yield from iter_jsonl(path, shard_id=sid, text_field=source.get("text_field", "text"),
                              id_field=source.get("id_field", "id"), title_field=source.get("title_field", "title"))
    elif kind == "text":
        path = _resolve(base, source["path"])
        text = path.read_text(encoding="utf-8")
        rid = str(source.get("record_id") or f"{sid}:{path.name}")
        yield CorpusRecord(rid, str(source.get("title") or path.stem), text, str(path), sid, {"path": str(path)})
    elif kind == "directory":
        path = _resolve(base, source["path"])
        yield from _directory_records(path, shard_prefix=sid, glob=source.get("glob", "**/*"))
    elif kind == "inline":
        yield from _inline_records(source, shard_id=sid)
    elif kind in {"huggingface", "hf"}:
        yield from _hf_records(source)
    else:
        raise ValueError(f"unsupported corpus source kind {kind!r}")


def load_sources(sources: Iterable[dict], *, root: str | Path = ".", max_records: int | None = None) -> list[CorpusRecord]:
    out: list[CorpusRecord] = []
    for source in sources:
        for rec in iter_source(source, root=root):
            out.append(rec)
            if max_records is not None and len(out) >= int(max_records):
                return out
    if not out:
        raise ValueError("corpus sources produced no records")
    return out


def write_manifest(records: Iterable[CorpusRecord], path: str | Path) -> None:
    """Write a portable JSONL snapshot of record metadata/text for small research fixtures.

    Large corpora should keep authoritative source shards external and use the DOCSEP tape +
    sidecar compiler instead of duplicating text here.
    """
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r.to_dict(), ensure_ascii=False) + "\n")
