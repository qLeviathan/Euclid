from __future__ import annotations
import argparse, json, time
from pathlib import Path

from caslo_lm.corpus.shards import load_manifest
from caslo_lm.qa import CASLOQuestionAnswerer

QUESTIONS=[
    {
        'id':'fineweb-clara',
        'question':'What fundraiser was arranged to help Clara Woodward?',
        'expected_contains':'Car Wash',
        'expected_source':'fineweb-clara',
    },
    {
        'id':'fineweb-spencer',
        'question':"What happened to Shawntae Spencer's season after his knee injury?",
        'expected_contains':'miss the rest of the season',
        'expected_source':'fineweb-49ers',
    },
    {
        'id':'fineweb-insurance',
        'question':'Why was George Johannesen surprised by a letter from his insurance company?',
        'expected_contains':'Estate of George Johannesen',
        'expected_source':'fineweb-insurance',
    },
    {
        'id':'fineweb-motorcycle',
        'question':'What did the motorcycle rider actually do?',
        'expected_contains':'intense ride',
        'expected_source':'fineweb-motorcycle',
    },
    {
        'id':'caslo-context',
        'question':'How many context tokens were in the largest hyperscale run?',
        'expected_contains':'67,108,864',
        'expected_source':None,
    },
    {
        'id':'caslo-nodes',
        'question':'How many hierarchy nodes were used in the 67 million token run?',
        'expected_contains':'279,620',
        'expected_source':None,
    },
    {
        'id':'caslo-schedule',
        'question':'Which schedule was selected in the 67 million token integrated run?',
        'expected_contains':'low_to_high',
        'expected_source':'caslo-hyperscale-report',
    },
    {
        'id':'fineweb-kilimanjaro',
        'question':'Who climbed Mount Kilimanjaro on his hands?',
        'expected_contains':'Spencer West',
        'expected_source':'fineweb-preview-kilimanjaro',
    },
    {
        'id':'fineweb-nations',
        'question':'How many nations convened for the Nuclear Security Summit?',
        'expected_contains':'47 nations',
        'expected_source':'fineweb-preview-nuclear',
    },
    {
        'id':'fineweb-summit-location',
        'question':'Where did world leaders convene for the Nuclear Security Summit?',
        'expected_contains':'Washington',
        'expected_source':'fineweb-preview-nuclear',
    },
    {
        'id':'fineweb-johnson-date',
        'question':'When did Dr. Milton Johnson Jr. die?',
        'expected_contains':'July 27',
        'expected_source':'fineweb-preview-johnson',
    },
    {
        'id':'fineweb-acem-sessions',
        'question':'How many sessions does an Acem beginner meditation course usually have?',
        'expected_contains':'2-4 sessions',
        'expected_source':'fineweb-preview-acem',
    },
    {
        'id':'fineweb-rx-project',
        'question':'What programming project came out of the Cloud Programmability Division at Microsoft?',
        'expected_contains':'Reactive Extensions for .NET',
        'expected_source':'fineweb-preview-rx',
    },
    {
        'id':'fineweb-walmart',
        'question':'What were Bella Vista residents opposing?',
        'expected_contains':'opposed rezoning',
        'expected_source':'fineweb-preview-walmart',
    },
    {
        'id':'fineweb-gymbag',
        'question':'What is the gym bag intended to transport?',
        'expected_contains':'damp gym clothes',
        'expected_source':'fineweb-preview-gymbag',
    },
    {
        'id':'fineweb-whiskey',
        'question':'What does the whiskey writer say whiskey is about?',
        'expected_contains':'stories and anecdotes',
        'expected_source':'fineweb-preview-whiskey',
    },
    {
        'id':'unsupported',
        'question':'What is the capital of Mars?',
        'expected_contains':'Not supported',
        'expected_source':None,
        'unsupported':True,
    },
]


def run(root:Path,manifest:str='data/qa_available_manifest.json',physicalize:bool=True)->dict:
    records=load_manifest(root/manifest)
    t0=time.perf_counter(); qa=CASLOQuestionAnswerer(records); build_s=time.perf_counter()-t0
    rows=[]; passed=0
    for spec in QUESTIONS:
        q0=time.perf_counter(); r=qa.ask(spec['question'],physicalize=physicalize); dt=time.perf_counter()-q0
        ans_ok=spec['expected_contains'].lower() in r.answer.lower()
        support_ok=(not r.supported) if spec.get('unsupported') else r.supported
        source_ok=True
        if spec.get('expected_source'):
            source_ok=bool(r.evidence and r.evidence[0].template_id==spec['expected_source']) or any(
                e.template_id==spec['expected_source'] for e in r.evidence[:3]
            )
        ok=ans_ok and support_ok and source_ok
        passed+=int(ok)
        rows.append({
            'id':spec['id'],'question':spec['question'],'answer':r.answer,'supported':r.supported,
            'expected_contains':spec['expected_contains'],'pass':ok,'seconds':dt,
            'evidence_top3':[e.to_dict() for e in r.evidence[:3]],
            'intent':r.intent.to_dict(),'reason':r.reason,
            'ladder_check':r.ladder_check,
            'physical_summary':{
                'events':len(r.physical_trace),
                'question_tokens':sum(1 for x in r.physical_trace if x.get('role')=='question'),
                'answer_tokens':sum(1 for x in r.physical_trace if x.get('role')=='answer'),
                'cycles':sum(int(x.get('cycles',0)) for x in r.physical_trace),
                'rules':sum(int(x.get('rules',0)) for x in r.physical_trace),
                'touched_sum':sum(int(x.get('touched',0)) for x in r.physical_trace),
            }
        })
    return {
        'experiment':'caslo-multishard-evidence-qa-v1',
        'manifest':manifest,'build_seconds':build_s,'corpus':qa.stats(),
        'questions':len(rows),'passed':passed,'accuracy':passed/max(1,len(rows)),
        'rows':rows,
        'claims':{
            'answer_mode':'extractive/evidence-first; no embeddings or external answer model',
            'question_and_answer_physically_event_sourced':physicalize,
            'unsupported_queries_can_abstain':True,
            'fineweb_full_shard_claim':False,
            'note':'Current runtime manifest combines the cached FineWeb viewer fixture with independent CASLO text shards. The included fetcher expands this to arbitrary FineWeb Viewer offset blocks when outbound dataset access is available.'
        }
    }


def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--root',default='.'); ap.add_argument('--manifest',default='data/qa_available_manifest.json'); ap.add_argument('--out',default='results/qa/available_data_qa.json'); ap.add_argument('--no-physical',action='store_true'); a=ap.parse_args()
    root=Path(a.root).resolve(); r=run(root,a.manifest,not a.no_physical); out=root/a.out; out.parent.mkdir(parents=True,exist_ok=True); out.write_text(json.dumps(r,indent=2,ensure_ascii=False),encoding='utf-8')
    print(json.dumps({'passed':r['passed'],'questions':r['questions'],'accuracy':r['accuracy'],'records':r['corpus']['records'],'shards':r['corpus']['shards'],'out':str(out)},indent=2))

if __name__=='__main__': main()
