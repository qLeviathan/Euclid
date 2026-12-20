#!/usr/bin/env python3
from __future__ import annotations
import argparse,json
from pathlib import Path
import numpy as np

ap=argparse.ArgumentParser(description='Validate CASLO u16 DOCSEP token tape against document sidecar.')
ap.add_argument('--tape',required=True);ap.add_argument('--documents',required=True);ap.add_argument('--out')
a=ap.parse_args()
tape=np.memmap(a.tape,dtype='<u2',mode='r'); docs=[]
with open(a.documents,'r',encoding='utf-8') as f:
    for line in f:
        if line.strip():docs.append(json.loads(line))
errors=[];prev=-1;lex=0
for i,d in enumerate(docs):
    s=int(d['token_start']);e=int(d['token_end'])
    if s<0 or e<s or e>=len(tape):errors.append(f'row {i}: invalid span {s}:{e}')
    if i==0 and s!=0:errors.append(f'row 0: first start must be 0, got {s}')
    if i>0 and s!=prev+1:errors.append(f'row {i}: start {s} != previous end+1 {prev+1}')
    if 0<=e<len(tape) and int(tape[e])!=65535:errors.append(f'row {i}: token_end {e} is not DOCSEP')
    if 0<=s<=e<=len(tape) and np.any(tape[s:e]==65535):errors.append(f'row {i}: DOCSEP inside document span')
    lex+=max(0,e-s);prev=e
if docs and prev!=len(tape)-1:errors.append(f'final token_end {prev} != tape last index {len(tape)-1}')
res={'ok':not errors,'documents':len(docs),'lexical_tokens':lex,'tape_cells':len(tape),'docsep_count':int(np.count_nonzero(tape==65535)),'errors':errors}
if a.out:Path(a.out).write_text(json.dumps(res,indent=2),encoding='utf-8')
print(json.dumps(res,indent=2))
if errors:raise SystemExit(1)
