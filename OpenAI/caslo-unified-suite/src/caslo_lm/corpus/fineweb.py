from __future__ import annotations
import json, hashlib
from pathlib import Path
from typing import Iterable, Iterator


def iter_documents(source: str | Path, text_field: str = "text") -> Iterator[str]:
    """Streaming corpus reader.

    .jsonl/.jsonl.gz may contain FineWeb-style rows with a text field. Plain text files are yielded as one document.
    The reader never requires the full corpus in memory.
    """
    p=Path(source)
    if p.suffix==".gz":
        import gzip
        fh=gzip.open(p,"rt",encoding="utf-8")
        is_jsonl=p.name.endswith(".jsonl.gz")
    else:
        fh=p.open("r",encoding="utf-8")
        is_jsonl=p.suffix in {".jsonl",".ndjson"}
    with fh:
        if is_jsonl:
            for line in fh:
                if not line.strip(): continue
                row=json.loads(line)
                text=row.get(text_field)
                if isinstance(text,str): yield text
        else:
            yield fh.read()


def corpus_manifest(source: str | Path, tokenizer, tokens_processed: int, documents: int, width: int, hierarchy: dict|None=None) -> dict:
    p=Path(source)
    h=hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""): h.update(chunk)
    return {
        "dataset_source": str(p),
        "source_sha256": h.hexdigest(),
        "tokenizer": getattr(tokenizer,"name",type(tokenizer).__name__),
        "vocabulary_size": getattr(tokenizer,"vocab_size",None),
        "tokens_processed": int(tokens_processed),
        "documents": int(documents),
        "caslo_width": int(width),
        "hierarchy": hierarchy or {"sentence":True,"paragraph":True,"document":True},
    }
