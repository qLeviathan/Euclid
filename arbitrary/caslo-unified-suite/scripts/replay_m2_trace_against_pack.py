#!/usr/bin/env python3
from __future__ import annotations
import argparse,gzip,json
from pathlib import Path
from caslo_lm.memory.fm_pack import CorpusPack


def open_trace(p):
    return gzip.open(p,'rt',encoding='utf-8') if str(p).endswith('.gz') else open(p,'r',encoding='utf-8')

def span(row):
    for k in ('frame_span','tape_span','context_span'):
        x=row.get(k)
        if isinstance(x,(list,tuple)) and len(x)==2:return int(x[0]),int(x[1])
    return None

def expected_candidates(row):
    for k in ('longterm_candidates','candidate_dict','candidates'):
        x=row.get(k)
        if isinstance(x,dict): return {int(t):int(c) for t,c in x.items()}
        if isinstance(x,list):
            out={}
            for z in x:
                if isinstance(z,dict) and 'token_id' in z:out[int(z['token_id'])]=int(z.get('support',z.get('count',1)))
            if out:return out
    return None

ap=argparse.ArgumentParser(description='Replay captured long-term M-2 retrieval rows against an M-2C+ corpus pack.')
ap.add_argument('--pack',required=True)
ap.add_argument('--trace',required=True)
ap.add_argument('--out',required=True)
ap.add_argument('--longterm-label',default='long')
a=ap.parse_args(); pack=CorpusPack.load(a.pack)
checked=failures=token_failures=skipped=0; examples=[]
with open_trace(a.trace) as f:
  for line_no,line in enumerate(f,1):
    if not line.strip():continue
    row=json.loads(line); arm=str(row.get('serving_arm',row.get('arm',row.get('tier','')))).lower()
    if a.longterm_label and a.longterm_label.lower() not in arm:continue
    order=int(row.get('serving_order',row.get('order',0)) or 0)
    hist=row.get('history_ids')
    if hist is None:
        sp=span(row)
        if sp is not None: hist=[int(x) for x in pack.tape[sp[0]:sp[1]].tolist() if int(x)!=pack.docsep]
    exp=expected_candidates(row)
    if hist is None or order<=0 or exp is None:
        skipped+=1;continue
    got=pack.exact_candidates(hist,max_order=order,top_k=None,allow_root=False)
    gd={int(t):int(c) for t,c in got.candidates}
    checked+=1
    ok=(got.order==order and gd==exp)
    if not ok:failures+=1
    y=row.get('y',row.get('token_id',row.get('emitted_token')))
    if y is not None and gd:
        # Resolver reproduction under unique/maximum support is an optional secondary check.
        best=sorted(gd.items(),key=lambda z:(-z[1],z[0]))[0][0]
        if int(y)!=best and len([1 for _,c in gd.items() if c==max(gd.values())])==1: token_failures+=1
    if len(examples)<5:examples.append({'line':line_no,'order':order,'expected':exp,'got':gd,'interval':got.interval.to_dict(),'source_spans':[x.to_dict() for x in got.source_spans],'ok':ok})
res={'checked':checked,'candidate_dict_failures':failures,'resolver_unique_max_failures':token_failures,'skipped_schema_rows':skipped,'examples':examples,
     'note':'frame/tape/context spans are interpreted as token indices into the DOCSEP tape; adapt field mapping if the estate trace stores byte offsets.'}
Path(a.out).write_text(json.dumps(res,indent=2),encoding='utf-8');print(json.dumps(res,indent=2))
