from __future__ import annotations

import argparse, json, time
from pathlib import Path

from caslo_lm.runtime.bundle import load_bundle
from caslo_lm.qa.multistep_math import MultiStepMathReasoner


def metrics(result):
    steps=result.math.get('steps',[]) if hasattr(result,'math') else []
    transitions=[t for s in steps for t in s.get('transitions',[])]
    return {
        'math_steps':len(steps), 'state_transitions':len(transitions),
        'rules':sum(int(t.get('rules',0)) for t in transitions),
        'cycles':sum(int(t.get('cycles',0)) for t in transitions),
        'touched_sum':sum(int(t.get('touched',0)) for t in transitions),
    }


def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--model',default='models/caslo_default'); ap.add_argument('--out',default='results/monolith_multistep_math.json'); a=ap.parse_args()
    b=load_bundle(a.model,load_source_records=False,prewarm='metadata')
    programs=json.loads((Path(a.model)/'reasoning_programs.json').read_text())['programs']
    rows=[]
    for spec in programs:
        pair={}
        for mode in ('zeck_chunk','unit'):
            r=MultiStepMathReasoner(b.relations,b.pack.tokenizer,width=max(128,int(b.config['generation']['fabric_width'])),
                                    temporal_base=int(b.config['generation']['temporal_base']),max_steps=4096,transition_mode=mode)
            t0=time.perf_counter(); x=r.run(spec,physicalize=False); dt=time.perf_counter()-t0
            pair[mode]={'supported':x.supported,'answer':x.answer,'output':x.math.get('output',{}),'latency_ms':dt*1000,**metrics(x)}
        pair['semantic_parity']=pair['zeck_chunk']['supported'] and pair['unit']['supported'] and pair['zeck_chunk']['output']==pair['unit']['output']
        rows.append({'program_id':spec['id'],'question':spec['question'],**pair})
    out={'bundle':str(Path(a.model).resolve()),'programs':rows,'parity_passed':sum(x['semantic_parity'] for x in rows),'total':len(rows)}
    p=Path(a.out); p.parent.mkdir(parents=True,exist_ok=True); p.write_text(json.dumps(out,indent=2),encoding='utf-8'); print(json.dumps(out,indent=2))

if __name__=='__main__': main()
