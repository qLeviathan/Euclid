from __future__ import annotations
import argparse, hashlib, json, time
from pathlib import Path

from caslo_live.zeckendorf import encode, bitstring
from caslo_lm.corpus.natural import ExactLexicalTokenizer, prepare_document
from caslo_lm.memory.natural_hierarchy import NaturalHierarchyMemory
from caslo_lm.memory.semantic_retrieve import StructuralSemanticIndex
from caslo_lm.memory.compact_ngram import CompactNGramMemory
from caslo_lm.generation.natural_model import NaturalHierarchicalCASLOModel

FILLER_PATHS=[
    'docs/CONSTRUCTION_SPEC.txt','DERIVATION.md','README.md','results/FINAL_REPORT.md',
    'results/HYPERSCALE_REPORT.md','prompts/CASLO_SYSTEM_PROMPT.md','docs/FAVEL_COWORK_HANDOFF.md',
    'docs/ZECKENDORF_SOURCE_MAP.md','docs/INTEGRATED_ARCHITECTURE.md','PRODUCTION_STATUS.md'
]
QUERIES={
 'fineweb-motorcycle': 'A man was about to take his brand new motorcycle for a spin, but the setup was misleading. What happened next?',
 'fineweb-49ers': 'What happened after 49ers cornerback Shawntae Spencer tore a ligament in his left knee?',
 'fineweb-insurance': 'Why was George Johannesen surprised by a letter even though he was still alive?',
 'fineweb-clara': 'What fundraiser was arranged to help two-year-old Clara Woodward after her cancer diagnosis?',
}

def run(root:Path,target_tokens:int=8_000_000,max_new_tokens:int=28)->dict:
    fixture=root/'data/fineweb_viewer_sample.json'
    if not fixture.exists():
        raise FileNotFoundError('FineWeb viewer fixture is not materialized. Run: python scripts/fetch_fineweb_viewer_fixture.py')
    rows=json.loads(fixture.read_text())['rows']
    source_texts=[r['text'] for r in rows]
    fillers=[(p,(root/p).read_text(encoding='utf-8')) for p in FILLER_PATHS]
    tok=ExactLexicalTokenizer().fit(source_texts+[x[1] for x in fillers]+list(QUERIES.values())).freeze()
    source_docs=[prepare_document(r['id'],r['title'],r['text'],tok) for r in rows]
    filler_docs=[prepare_document(f'filler-{i}',p,text,tok) for i,(p,text) in enumerate(fillers)]
    hierarchy=NaturalHierarchyMemory(tok,anchor_len=16)
    local=CompactNGramMemory(max_context=4)
    for d in filler_docs: local.observe(d.token_ids)
    model=NaturalHierarchicalCASLOModel(tok,hierarchy,local,width=2048,temporal_base=32,tail_len=96)
    start=time.perf_counter()
    source_doc_nodes={}
    for d in source_docs:
        source_doc_nodes[d.template_id]=hierarchy.observe_document(d)
        model.total_physical_value += model._document_weight(d)
        model.context_tokens += d.token_count
        model.tail.extend(d.token_ids[-model.tail.maxlen:])
    filler_instances=0
    while model.context_tokens < target_tokens:
        for d in filler_docs:
            model.observe_document(d); filler_instances += 1
            if model.context_tokens >= target_tokens: break
    prime_seconds=time.perf_counter()-start
    model.finalize_context()
    index_start=time.perf_counter(); index=StructuralSemanticIndex(hierarchy).build(); index_seconds=time.perf_counter()-index_start
    retrieval_controls={}
    for sid,q in QUERIES.items():
        lk,rank=index.retrieve(q,top_k=5)
        exact_ids=tuple(tok.encode(q))
        exact=hierarchy.lookup_anchor(exact_ids)
        retrieval_controls[sid]={
            'query':q,'exact_anchor_found':exact.found,'semantic':lk.to_dict(),'top5':rank,
            'correct_template': bool(lk.found and hierarchy.nodes[lk.node_id].template_id==sid)
        }
    main_id='fineweb-motorcycle'; query=QUERIES[main_id]
    qids=model.append_prompt(query)
    lookup,ranked=model.activate_semantic_recall(query,index)
    if not lookup.found: raise AssertionError('semantic lookup failed')
    if hierarchy.nodes[lookup.node_id].template_id != main_id: raise AssertionError('semantic lookup chose wrong FineWeb record')
    expected=index.continuation_after_match(lookup)[:max_new_tokens]
    initial_value=model.total_physical_value
    gen_start=time.perf_counter(); generated,traces=model.generate(max_new_tokens=len(expected),capture_first=1); gen_seconds=time.perf_counter()-gen_start
    generated=tuple(generated); exact=generated==tuple(expected[:len(generated)])
    physical_exact=model.fabric.snapshot()==encode(initial_value+sum(model._weight(t) for t in generated))
    return {
      'experiment':'semantic-fineweb-long-context-v1',
      'source':{
        'dataset':'HuggingFaceFW/fineweb','surface':'Hugging Face Dataset Viewer default/train preview',
        'source_records':len(source_docs),'source_ids':[d.template_id for d in source_docs],
        'fineweb_source_excluded_from_local_ngram':True,
      },
      'context':{'tokens_before_query':model.context_tokens-len(qids)-len(generated),'target_tokens':target_tokens,
                 'filler_instances':filler_instances,'prime_seconds':prime_seconds,
                 'prime_tokens_per_sec':target_tokens/prime_seconds if prime_seconds else None,
                 'hierarchy':hierarchy.stats(),'semantic_index_records':len(index.records),'semantic_index_seconds':index_seconds},
      'retrieval_controls':retrieval_controls,
      'main_query':{
        'query':query,'query_tokens':len(qids),'exact_anchor_found':hierarchy.lookup_anchor(qids).found,
        'lookup':lookup.to_dict(),'ranked':ranked,
        'source_text_sha256': hashlib.sha256(hierarchy.record_text(lookup.node_id).encode('utf-8')).hexdigest(),
      },
      'generation':{
        'generated_text':tok.decode(generated),'generated_tokens':list(generated),'expected_tokens':list(expected),
        'exact_source_continuation':exact,'physical_replay_exact':physical_exact,
        'seconds':gen_seconds,'tokens_per_sec':len(generated)/gen_seconds if gen_seconds else None,
        'first_step':traces[0] if traces else None,
      },
      'claims':{
        'query_is_not_exact_anchor':not hierarchy.lookup_anchor(qids).found,
        'all_four_paraphrase_retrievals_top1_correct':all(x['correct_template'] for x in retrieval_controls.values()),
        'distant_structural_retrieval_changes_generation':bool(exact and lookup.distance and lookup.distance>1000),
        'held_out_fineweb_quality_claim':False,
        'note':'FineWeb examples are real dataset-viewer rows; this is a paraphrase retrieval theorem, not a representative FineWeb shard benchmark.'
      }
    }

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--root',default='.'); ap.add_argument('--target-tokens',type=int,default=8_000_000); ap.add_argument('--max-new-tokens',type=int,default=28); ap.add_argument('--out',default='results/semantic_fineweb_long_context.json'); a=ap.parse_args()
    root=Path(a.root).resolve(); r=run(root,a.target_tokens,a.max_new_tokens); out=root/a.out; out.parent.mkdir(parents=True,exist_ok=True); out.write_text(json.dumps(r,indent=2,ensure_ascii=False))
    print(json.dumps({'context_tokens':r['context']['tokens_before_query'],'all_retrievals':r['claims']['all_four_paraphrase_retrievals_top1_correct'],'exact_anchor_found':r['main_query']['exact_anchor_found'],'generated_token_count':len(r['generation']['generated_tokens']),'exact':r['generation']['exact_source_continuation'],'physical':r['generation']['physical_replay_exact'],'out':str(out)},indent=2,ensure_ascii=False))
if __name__=='__main__': main()
