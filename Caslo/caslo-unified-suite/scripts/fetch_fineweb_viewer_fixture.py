#!/usr/bin/env python3
"""Fetch the small public FineWeb Dataset Viewer fixture used by the semantic demo.

The repository does not need to redistribute source documents. This script asks the
Hugging Face datasets-server rows API for four public default/train rows and writes
`data/fineweb_viewer_sample.json` locally. The fetched text remains attributable to
its source metadata.
"""
from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

DATASET = "HuggingFaceFW/fineweb"
CONFIG = "default"
SPLIT = "train"
ROWS = [
    ("fineweb-clara", "Car Wash For Clara", 2),
    ("fineweb-49ers", "Spencer Done", 14),
    ("fineweb-motorcycle", "Unique Motorcycle Trick", 23),
    ("fineweb-insurance", "Insurance Company Declares Living Man Dead", 26),
]
ENDPOINT = "https://datasets-server.huggingface.co/rows"


def fetch_row(offset: int) -> dict:
    params = urlencode({"dataset": DATASET, "config": CONFIG, "split": SPLIT, "offset": offset, "length": 1})
    req = Request(f"{ENDPOINT}?{params}", headers={"User-Agent": "caslo-research/0.7"})
    with urlopen(req, timeout=60) as resp:
        payload = json.load(resp)
    rows = payload.get("rows") or []
    if not rows:
        raise RuntimeError(f"no Dataset Viewer row returned at offset {offset}")
    return rows[0].get("row", rows[0])


def main() -> None:
    out_rows = []
    for rid, title, offset in ROWS:
        row = fetch_row(offset)
        text = row.get("text")
        if not isinstance(text, str) or not text.strip():
            raise RuntimeError(f"FineWeb row {offset} has no text")
        out_rows.append({
            "id": rid,
            "title": title,
            "text": text,
            "viewer_offset": offset,
            "fineweb_id": row.get("id"),
            "url": row.get("url"),
            "dump": row.get("dump"),
            "date": row.get("date"),
        })
    out = Path(__file__).resolve().parents[1] / "data" / "fineweb_viewer_sample.json"
    out.write_text(json.dumps({
        "source": f"{DATASET} Dataset Viewer {CONFIG}/{SPLIT}",
        "rows": out_rows,
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"ok": True, "rows": len(out_rows), "out": str(out)}, indent=2))


if __name__ == "__main__":
    main()
