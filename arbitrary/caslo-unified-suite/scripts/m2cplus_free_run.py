#!/usr/bin/env python3
from __future__ import annotations
import argparse,json
from caslo_lm.corpus.shards import load_manifest
from caslo_lm.memory.fm_pack import CorpusPack
from caslo_lm.generation.m2cplus import M2CPlusModel

ap=argparse.ArgumentParser(description='Compare frozen M-2 and tri-domain M-2C+ on one prompt.')
ap.add_argument('--manifest',default='data/fineweb_runtime84_manifest.json')
ap.add_argument('--prompt',required=True)
ap.add_argument('--max-new',type=int,default=256)
a=ap.parse_args()
records=load_manifest(a.manifest);pack=CorpusPack.build(records)
rows={}
for policy in ('frozen_m2_live_first','tri_domain_v1'):
    r=M2CPlusModel(records,pack=pack,width=64,temporal_base=8).run(a.prompt,max_new=a.max_new,policy=policy)
    rows[policy]={'text':r.generated_text,'orbit':r.orbit,'novelty':r.novelty,'steps':len(r.trace)}
print(json.dumps(rows,indent=2,ensure_ascii=False))
