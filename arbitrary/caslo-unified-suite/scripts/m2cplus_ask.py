#!/usr/bin/env python3
from __future__ import annotations
import argparse, json
from caslo_lm.corpus.shards import load_manifest
from caslo_lm.memory.fm_pack import CorpusPack
from caslo_lm.generation.m2cplus import M2CPlusModel

ap=argparse.ArgumentParser(description='Ask the three-domain CASLO M-2C+ runtime a typed/provenance-backed question.')
ap.add_argument('--manifest',default='data/fineweb_runtime84_manifest.json')
ap.add_argument('--question',required=True)
ap.add_argument('--max-new',type=int,default=256)
ap.add_argument('--trace-out')
a=ap.parse_args()
records=load_manifest(a.manifest); pack=CorpusPack.build(records)
model=M2CPlusModel(records,pack=pack,width=64,temporal_base=8)
run=model.run(a.question,max_new=a.max_new,policy='tri_domain_v1',reasoning_question=a.question)
out=run.to_dict()
if a.trace_out:
    open(a.trace_out,'w',encoding='utf-8').write(json.dumps(out,indent=2,ensure_ascii=False))
print(out['generated_text'])
print(json.dumps({'steps':len(out['trace']),'orbit':out['orbit'],'novelty':out['novelty'],
                  'reasoning_supported':bool(out['reasoning'] and out['reasoning'].get('supported')),
                  'final_state':out['final_state']},indent=2))
