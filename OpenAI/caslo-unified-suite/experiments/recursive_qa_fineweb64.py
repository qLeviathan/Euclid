from __future__ import annotations
import argparse, json, resource, time
from pathlib import Path

from caslo_lm.corpus.shards import load_manifest
from caslo_lm.qa import CASLOQuestionAnswerer, RecursiveStateAnswerer

QUESTIONS = [
    "Which number is larger: nations at the Nuclear Security Summit or experiments in the Magic School Bus polymer science kit, and by how many?",
    "Which number is larger: percent discount advertised by Ewatches or percent lower risk of cancer death from following WCRF and AICR recommendations, and by how many?",
    "Which number is larger: dollars in the MicroCenter coupon or dollars adults paid for Rollins College Athletics admission, and by how many?",
    "Which number is larger: points Pedrosa trailed Lorenzo by or age Daniel Beard shattered his elbow, and by how many?",
]


def compact_result(r):
    return {
        "question": r.question,
        "supported": r.supported,
        "answer": r.answer,
        "reason": r.reason,
        "leaves": [x.to_dict() for x in r.leaves],
        "ordered_fold": r.ordered_fold,
        "difference_summary": r.difference_summary,
        "difference_walk": [x.to_dict() for x in r.difference_walk],
        "answer_recursion": r.answer_recursion,
    }


def run(manifest: str):
    records = load_manifest(manifest)
    baseline = [r for r in records if not r.shard_id.startswith("fineweb-runtime-")]

    t0=time.perf_counter(); qa14=CASLOQuestionAnswerer(baseline, anchor_len=8); build14=time.perf_counter()-t0
    t0=time.perf_counter(); qa64=CASLOQuestionAnswerer(records, anchor_len=8); build64=time.perf_counter()-t0
    rqa=RecursiveStateAnswerer(qa64)

    # Explicit before/after corpus control: the new Magic School Bus fact is absent from baseline.
    baseline_probe=qa14.ask("How many experiments in the Magic School Bus polymer science kit?", physicalize=False)
    expanded_probe=qa64.ask("How many experiments in the Magic School Bus polymer science kit?", physicalize=False)

    rows=[]
    for q in QUESTIONS:
        t=time.perf_counter(); r=rqa.ask(q); dt=time.perf_counter()-t
        row=compact_result(r); row["seconds"]=dt; rows.append(row)

    main=rows[0]
    return {
        "experiment":"CASLO recursive multi-evidence QA over expanded FineWeb viewer-derived runtime corpus",
        "scientific_scope": {
            "raw_parquet_downloaded": False,
            "expanded_records_are_viewer_derived_summaries": True,
            "claim": "tests deterministic multi-evidence answer construction and recursive Fibbinary state dynamics; not general FineWeb QA accuracy or physical energy",
        },
        "corpus_scaling": {
            "baseline_records":len(baseline),"expanded_records":len(records),
            "record_growth":len(records)-len(baseline),"record_multiplier":len(records)/max(1,len(baseline)),
            "baseline_build_seconds":build14,"expanded_build_seconds":build64,
            "baseline_stats":qa14.stats(),"expanded_stats":qa64.stats(),
            "baseline_new_fact_supported":baseline_probe.supported,
            "expanded_new_fact_supported":expanded_probe.supported,
            "expanded_new_fact_answer":expanded_probe.answer,
        },
        "compositional_benchmark": {
            "questions":len(rows),
            "supported":sum(bool(x["supported"]) for x in rows),
            "all_supported":all(bool(x["supported"]) for x in rows),
            "results":rows,
        },
        "main_state_space_example": {
            "question":main["question"],"answer":main["answer"],
            "leaf_states":[{"subject":x["subject"],"value":x["value"],"bits":x["state_bits"],"shard":x["evidence"][0]["shard_id"]} for x in main["leaves"]],
            "ordered_fold":main["ordered_fold"],
            "difference":main["difference_summary"],
            "walk_first":main["difference_walk"][:5],
            "walk_last":main["difference_walk"][-5:],
            "answer_tokens":len(main["answer_recursion"]),
            "answer_final_bits":main["answer_recursion"][-1]["after_bits"] if main["answer_recursion"] else "0",
            "answer_cycles":sum(x["cycles"] for x in main["answer_recursion"]),
            "answer_rules":sum(x["rules"] for x in main["answer_recursion"]),
            "answer_touched":sum(x["touched"] for x in main["answer_recursion"]),
        },
        "max_rss_mib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,
    }


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--manifest',default='data/fineweb_runtime64_manifest.json')
    p.add_argument('--out',default='results/recursive_qa_fineweb64.json')
    a=p.parse_args()
    result=run(a.manifest)
    op=Path(a.out); op.parent.mkdir(parents=True,exist_ok=True)
    op.write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding='utf-8')
    print(json.dumps({
        "baseline_records":result["corpus_scaling"]["baseline_records"],
        "expanded_records":result["corpus_scaling"]["expanded_records"],
        "new_fact_before":result["corpus_scaling"]["baseline_new_fact_supported"],
        "new_fact_after":result["corpus_scaling"]["expanded_new_fact_supported"],
        "questions":result["compositional_benchmark"]["questions"],
        "supported":result["compositional_benchmark"]["supported"],
        "main_answer":result["main_state_space_example"]["answer"],
        "difference":result["main_state_space_example"]["difference"],
        "max_rss_mib":result["max_rss_mib"],
        "out":str(op),
    },indent=2))

if __name__=='__main__': main()
