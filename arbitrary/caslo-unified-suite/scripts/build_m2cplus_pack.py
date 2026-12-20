#!/usr/bin/env python3
from __future__ import annotations
import argparse, json, time
from pathlib import Path
from caslo_lm.corpus.shards import load_manifest
from caslo_lm.memory.fm_pack import CorpusPack

ap=argparse.ArgumentParser(description='Build exact DOCSEP-aware CASLO M-2C+ reference corpus pack.')
ap.add_argument('--manifest',required=True)
ap.add_argument('--out',required=True)
a=ap.parse_args()
records=load_manifest(a.manifest)
t=time.perf_counter(); pack=CorpusPack.build(records); build=time.perf_counter()-t
pack.save(a.out)
bytes_on_disk=sum(p.stat().st_size for p in Path(a.out).rglob('*') if p.is_file())
print(json.dumps({'records':len(records),'build_seconds':build,'serialized_bytes':bytes_on_disk,'stats':pack.stats()},indent=2))
