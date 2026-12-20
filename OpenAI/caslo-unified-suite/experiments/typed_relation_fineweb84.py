from __future__ import annotations
import argparse,json,time,resource
from pathlib import Path
from caslo_lm.corpus.shards import load_manifest
from caslo_lm.qa import build_typed_relation_graph, RecursiveTypedRelationAnswerer
from caslo_lm.qa.typed_relations import recursive_relation_state

QUESTIONS=[
'Which company was the Cloud Programmability Division part of, what did it produce, and what programming did Reactive Extensions support?',
'Where is the commuter rail battery, what charges it, and when is the stored energy reused?',
'What did Knox College host in the Lincoln-Douglas story, when did it honor Lincoln, and who directs its Lincoln Studies Center?',
'Who demonstrated the Wireless Energy Resonant Link, where, and what might it eliminate by 2050?',
'Who exhibited the champion steer, how much did it weigh and sell for, who bought it, and where was it donated?',
'How many percentage points higher was the central-city share of private schools than public schools?',
'Which Miracle Worker dates are corroborated by both shards?',
'Which pneumonia severity scoring systems are independently named in both shards?',
]

def main():
 ap=argparse.ArgumentParser(); ap.add_argument('--manifest',default='data/fineweb_runtime84_manifest.json'); ap.add_argument('--out',default='results/typed_relation_fineweb84.json'); a=ap.parse_args()
 rows=load_manifest(a.manifest)
 t=time.perf_counter(); g=build_typed_relation_graph(rows); graph_s=time.perf_counter()-t
 reasoner=RecursiveTypedRelationAnswerer(rows)
 answers=[]
 for q in QUESTIONS:
  t=time.perf_counter(); r=reasoner.ask(q); dt=time.perf_counter()-t
  answers.append({'seconds':dt,**r.to_dict()})
 depths=[]
 for d in [1,4,8,16,32,64,128,256,len(g.relations)]:
  t=time.perf_counter(); st,steps=recursive_relation_state(g.relations[:d],width=2048); dt=time.perf_counter()-t
  depths.append({'relations':d,'seconds':dt,'semantic_digits':len(st['semantic_state_bits']),'cycles':st['cycles'],'rules':st['rules'],'touched_sum':st['touched_sum']})
 # Expansion control: four questions whose evidence exists only in the added public viewer slice.
 base_rows=load_manifest('data/fineweb_runtime64_manifest.json')
 base_reasoner=RecursiveTypedRelationAnswerer(base_rows)
 expansion_questions=QUESTIONS[2:6]
 expansion_control=[{'question':q,'before64_supported':base_reasoner.ask(q).supported,'after84_supported':reasoner.ask(q).supported} for q in expansion_questions]
 out={'manifest':a.manifest,'records':len(rows),'shards':len(set(r.shard_id for r in rows)),'graph':g.stats(),'graph_build_seconds':graph_s,
      'answers':answers,'supported':sum(x['supported'] for x in answers),'total':len(answers),'proof_depth_scaling':depths,
      'expansion_control':expansion_control,
      'max_rss_mib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024}
 p=Path(a.out); p.parent.mkdir(parents=True,exist_ok=True); p.write_text(json.dumps(out,indent=2,ensure_ascii=False),encoding='utf-8')
 print(json.dumps({'records':out['records'],'shards':out['shards'],'graph':out['graph'],'supported':f"{out['supported']}/{out['total']}",'max_rss_mib':out['max_rss_mib'],'out':str(p)},indent=2))
if __name__=='__main__': main()
