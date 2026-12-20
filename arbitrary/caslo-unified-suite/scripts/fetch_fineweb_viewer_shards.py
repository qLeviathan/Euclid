#!/usr/bin/env python3
"""Fetch reproducible slices from the public Hugging Face FineWeb Dataset Viewer.

This intentionally uses the Viewer rows API rather than assuming the entire 15T-token
corpus is locally available. Each requested offset block becomes an independent JSON shard
with source metadata. Later the same CASLO shard manifest can point at preprocessed full
parquet shards without changing QA/retrieval semantics.
"""
from __future__ import annotations
import argparse, json, time
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ENDPOINT="https://datasets-server.huggingface.co/rows"
DATASET="HuggingFaceFW/fineweb"
CONFIG="default"
SPLIT="train"


def fetch(offset:int,length:int)->list[dict]:
    params=urlencode({"dataset":DATASET,"config":CONFIG,"split":SPLIT,"offset":offset,"length":length})
    req=Request(f"{ENDPOINT}?{params}",headers={"User-Agent":"caslo-research/qa-shards-v1"})
    with urlopen(req,timeout=90) as resp:
        payload=json.load(resp)
    out=[]
    for x in payload.get("rows") or []:
        row=x.get("row",x)
        text=row.get("text")
        if isinstance(text,str) and text.strip():
            out.append({
                "id":row.get("id") or f"fineweb:{offset+len(out)}",
                "title":row.get("url") or row.get("id") or f"FineWeb row {offset+len(out)}",
                "text":text,
                "viewer_offset":offset+len(out),
                "url":row.get("url"),"dump":row.get("dump"),"date":row.get("date"),
                "file_path":row.get("file_path"),"language":row.get("language"),
                "language_score":row.get("language_score"),"token_count":row.get("token_count"),
            })
    return out


def parse_blocks(spec:str)->list[tuple[int,int]]:
    out=[]
    for part in spec.split(','):
        part=part.strip()
        if not part: continue
        if ':' in part:
            a,b=part.split(':',1); out.append((int(a),min(100,max(1,int(b)))))
        else:
            out.append((int(part),100))
    return out


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--blocks',default='0:100,100000:100,1000000:100,10000000:100',
                    help='comma-separated offset:length blocks; Viewer max length is 100')
    ap.add_argument('--out-dir',default='data/fineweb_viewer_shards')
    ap.add_argument('--manifest',default='data/fineweb_viewer_shards_manifest.json')
    ap.add_argument('--sleep',type=float,default=0.2)
    a=ap.parse_args()
    root=Path(__file__).resolve().parents[1]
    outdir=root/a.out_dir; outdir.mkdir(parents=True,exist_ok=True)
    shards=[]; total=0
    for i,(offset,length) in enumerate(parse_blocks(a.blocks)):
        rows=fetch(offset,length)
        path=outdir/f'fineweb_default_train_{offset:012d}_{len(rows):03d}.json'
        path.write_text(json.dumps({
            "dataset":DATASET,"config":CONFIG,"split":SPLIT,"offset":offset,"requested_length":length,"rows":rows
        },indent=2,ensure_ascii=False),encoding='utf-8')
        shards.append({"kind":"json","path":str(path.relative_to(root)),"shard_id":f'fineweb-viewer-{offset:012d}',"rows_key":"rows"})
        total+=len(rows)
        print(json.dumps({"offset":offset,"rows":len(rows),"path":str(path)}))
        if a.sleep: time.sleep(a.sleep)
    manifest=root/a.manifest
    manifest.write_text(json.dumps({
        "dataset":DATASET,"config":CONFIG,"split":SPLIT,
        "note":"Viewer slices are reproducible sampling shards, not physical Common Crawl parquet shard identities.",
        "shards":shards,"records":total
    },indent=2),encoding='utf-8')
    print(json.dumps({"ok":True,"shards":len(shards),"records":total,"manifest":str(manifest)},indent=2))

if __name__=='__main__': main()
