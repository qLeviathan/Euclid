from __future__ import annotations

from collections import Counter, defaultdict
import gzip
import json
from pathlib import Path
import random
import statistics
import time

from caslo_lm.algebra.ahlbach_three_pass import add_three_pass
from caslo_lm.algebra.zeckendorf import encode_value
from caslo_lm.corpus.shards import load_manifest
from caslo_lm.memory.fm_pack import CorpusPack
from caslo_lm.generation.m2cplus import M2CPlusModel
from caslo_lm.qa.typed_relations import build_typed_relation_graph

ROOT=Path(__file__).resolve().parents[1]
MANIFEST=ROOT/'data/fineweb_runtime84_manifest.json'
OUT=ROOT/'results/m2cplus_calibration.json'
TRACE=ROOT/'results/m2cplus_trace.ndjson.gz'
PACKDIR=ROOT/'artifacts/m2cplus_reference_pack'


def build_explicit_oracle(records, tokenizer, max_order=8):
    tables=[defaultdict(Counter) for _ in range(max_order+1)]
    windows={d:set() for d in range(1,max_order+1)}
    for r in records:
        seq=tokenizer.encode(r.text)
        for i,tok in enumerate(seq):
            for d in range(1,min(max_order,i)+1):
                ctx=tuple(seq[i-d:i]); tables[d][ctx][tok]+=1
        for d in range(1,max_order+1):
            for i in range(max(0,len(seq)-d+1)):
                windows[d].add(tuple(seq[i:i+d]))
    return tables,windows


def fm_parity(pack, records, max_order=8):
    tables,windows=build_explicit_oracle(records,pack.tokenizer,max_order)
    checks=failures=0
    for d in range(1,max_order+1):
        for ctx,row in tables[d].items():
            got=pack.forward.continuation_histogram(ctx,docsep=pack.docsep)
            checks+=1
            if got!=row: failures+=1
    novelty_checks=novelty_failures=0
    # Every observed order-8 window must be found; deterministic perturbations of a subset
    # cross-check absent/present membership without a separate train8 production table.
    for w in windows.get(8,set()):
        novelty_checks+=1
        if pack.novel(w): novelty_failures+=1
    sample=list(windows.get(8,set()))[:256]
    for w in sample:
        if not w: continue
        z=list(w); z[-1]=(z[-1]+1) % max(1,pack.tokenizer.vocab_size)
        exp=tuple(z) not in windows[8]
        got=pack.novel(z)
        novelty_checks+=1
        if got!=exp: novelty_failures+=1
    return {"candidate_dict_checks":checks,"candidate_dict_failures":failures,
            "novelty_checks":novelty_checks,"novelty_failures":novelty_failures}


def threepass_parity(n=10000):
    rng=random.Random(0xC4510)
    failures=0; rewrites=windows=0
    for _ in range(n):
        a=rng.randrange(0,1<<80); b=rng.randrange(0,1<<80)
        got,tr=add_three_pass(encode_value(a),encode_value(b),trace=True)
        if got!=encode_value(a+b): failures+=1
        rewrites+=tr.total_rewrites; windows+=tr.total_windows
    return {"pairs":n,"failures":failures,"mean_rewrites":rewrites/n,"mean_windows":windows/n}


def free_runs(records,pack):
    eligible=[]
    for r in records:
        seq=pack.tokenizer.encode(r.text)
        if len(seq)>=52: eligible.append((r,seq))
        if len(eligible)>=6: break
    all_rows=[]; summaries=[]
    for j,(rec,seq) in enumerate(eligible):
        prompt=pack.tokenizer.decode(seq[:50])
        for policy in ('frozen_m2_live_first','tri_domain_v1','tri_domain_v2_structure_escape'):
            model=M2CPlusModel(records,pack=pack,width=64,temporal_base=8)
            run=model.run(prompt,max_new=128,policy=policy)
            for row in run.trace:
                x=dict(row); x.update({"run_kind":"free","run_id":f"free-{j}-{policy}","record_id":rec.record_id,"policy":policy})
                all_rows.append(x)
            onset=run.orbit['first_repeat_step']
            post=run.trace[onset:] if onset is not None else []
            domain_counts=Counter()
            post_domains=Counter()
            for i,row in enumerate(run.trace):
                ds='+'.join(row['arbitration']['winning_domains']); domain_counts[ds]+=1
                if onset is not None and i>=onset: post_domains[ds]+=1
            summaries.append({"record_id":rec.record_id,"policy":policy,"steps":len(run.trace),"orbit":run.orbit,
                              "novelty":run.novelty,"winner_domains":dict(domain_counts),"post_onset_domains":dict(post_domains),
                              "generated_prefix":run.generated_text[:240]})
    aggregate={}
    for policy in ('frozen_m2_live_first','tri_domain_v1','tri_domain_v2_structure_escape'):
        rows=[x for x in summaries if x['policy']==policy]
        onsets=[x['orbit']['first_repeat_step'] for x in rows if x['orbit']['first_repeat_step'] is not None]
        aggregate[policy]={
            "runs":len(rows),"looped":sum(x['orbit']['first_repeat_step'] is not None for x in rows),
            "median_first_repeat":statistics.median(onsets) if onsets else None,
            "mean_states_seen":sum(x['orbit']['states_seen'] for x in rows)/max(1,len(rows)),
            "training_novel_fraction":sum(x['novelty']['training'] for x in rows)/max(1,sum(x['novelty']['steps'] for x in rows)),
            "prompt_novel_fraction":sum(x['novelty']['prompt'] for x in rows)/max(1,sum(x['novelty']['steps'] for x in rows)),
            "state_novel_fraction":sum(x['novelty']['state'] for x in rows)/max(1,sum(x['novelty']['steps'] for x in rows)),
        }
    return summaries,aggregate,all_rows


def reasoning_runs(records,pack):
    questions=[
      'What did Knox College host in the Lincoln-Douglas story, when did it honor Lincoln, and who directs its Lincoln Studies Center?',
      'What did Justin Rattner demonstrate about wireless energy, where was it demonstrated, and what might it eliminate by 2050?',
      'Who exhibited the champion steer, what did it weigh, what did it sell for, who bought it, and where was it donated?',
      'How many percentage points higher was the central-city share of private schools than public schools?',
      'What did the Cloud Programmability Division produce as Reactive Extensions, and what kinds of programming does Reactive Extensions for .NET support?',
      'How does the commuter rail battery charge and when is its stored energy reused?',
      'Do both shards corroborate the dates for The Miracle Worker?',
      'Which pneumonia severity systems are corroborated by both independent shards?',
    ]
    results=[]; trace=[]
    for i,q in enumerate(questions):
        model=M2CPlusModel(records,pack=pack,width=64,temporal_base=8)
        run=model.run(q,max_new=128,policy='tri_domain_v1',reasoning_question=q)
        supported=bool(run.reasoning and run.reasoning.get('supported'))
        expected=run.reasoning.get('answer','') if run.reasoning else ''
        exact=(run.generated_text==expected) if supported else False
        result={"question":q,"supported":supported,"answer":run.generated_text,"expected":expected,"exact":exact,
                "steps":len(run.trace),"orbit":run.orbit,"novelty":run.novelty,
                "proof_kind":run.reasoning.get('proof_kind') if run.reasoning else None,
                "relations":run.reasoning.get('relations',[]) if run.reasoning else [],
                "first_decision":run.trace[0]['arbitration'] if run.trace else None,
                "first_physical":run.trace[0]['physical'] if run.trace else None}
        results.append(result)
        for row in run.trace:
            x=dict(row);x.update({"run_kind":"reasoning","run_id":f"qa-{i}","question":q,"policy":"tri_domain_v1"});trace.append(x)
    # Intervention: same Knox question with domain 3 removed.
    q=questions[0]
    ctrl=M2CPlusModel(records,pack=pack,width=64,temporal_base=8).run(q,max_new=54,policy='tri_domain_v1',reasoning_question=None)
    intervention={"question":q,"reasoning_on":results[0]['answer'],"reasoning_off":ctrl.generated_text,
                  "byte_equal":results[0]['answer']==ctrl.generated_text,
                  "first_domain_on":results[0]['first_decision']['winning_domains'] if results[0]['first_decision'] else [],
                  "first_domain_off":ctrl.trace[0]['arbitration']['winning_domains'] if ctrl.trace else []}
    for row in ctrl.trace:
        x=dict(row);x.update({"run_kind":"reasoning_control_off","run_id":"qa-0-control-off","question":q,"policy":"tri_domain_v1"});trace.append(x)
    return results,intervention,trace


def main():
    records=load_manifest(MANIFEST)
    t0=time.perf_counter(); pack=CorpusPack.build(records); build_s=time.perf_counter()-t0
    pack.save(PACKDIR)
    disk_bytes=sum(p.stat().st_size for p in PACKDIR.rglob('*') if p.is_file())
    parity=fm_parity(pack,records)
    three=threepass_parity()
    free_detail,free_agg,free_trace=free_runs(records,pack)
    qa,intervention,qa_trace=reasoning_runs(records,pack)
    graph=build_typed_relation_graph(records)
    report={
      "experiment":"CASLO M-2C+ three-domain calibration",
      "data_source":{"manifest":str(MANIFEST.relative_to(ROOT)),"records":len(records),"shards":len({r.shard_id for r in records}),
                     "record_ids":[r.record_id for r in records],"source_files":sorted({r.source for r in records})},
      "corpus_pack":{"build_seconds":build_s,"stats":pack.stats(),"serialized_bytes":disk_bytes,"directory":str(PACKDIR.relative_to(ROOT)),
                     "implementation_note":"reference differential FM pack; estate euclid/memory/fmindex.py remains the measured compact 32M/7.306 B-token implementation"},
      "fm_oracle_parity":parity,
      "threepass_oracle":three,
      "typed_graph":graph.stats(),
      "relation_id_law":"compact interned sequential IDs; no SHA-derived IDs on M-2C+ branch",
      "free_run":{"detail":free_detail,"aggregate":free_agg},
      "reasoning_runs":qa,
      "reasoning_intervention":intervention,
      "trace_file":str(TRACE.relative_to(ROOT)),
      "boundaries":[
        "84-record runtime corpus is a mechanism fixture, not full FineWeb.",
        "Reference FM builder uses in-memory prefix doubling and is not the estate production 10BT/full-FineWeb builder.",
        "tri_domain_v1 is a new arbitration experiment; frozen_m2_live_first remains the immutable M-2 control.",
        "logical activity/cycle/touched metrics are not joules.",
        "ECP5/iCE40 semantic cross-validation and board power comparison remain external hardware gates."
      ]
    }
    with gzip.open(TRACE,'wt',encoding='utf-8') as f:
        for row in free_trace+qa_trace:
            f.write(json.dumps(row,ensure_ascii=False)+'\n')
    OUT.write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf-8')
    print(json.dumps({"pack":pack.stats(),"parity":parity,"threepass":three,"free":free_agg,
                      "reasoning_exact":sum(x['exact'] for x in qa),"reasoning_total":len(qa),"intervention":intervention},indent=2))

if __name__=='__main__': main()
