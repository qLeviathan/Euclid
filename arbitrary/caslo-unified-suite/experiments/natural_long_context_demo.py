from __future__ import annotations

import argparse
import hashlib
import json
import time
from pathlib import Path

from caslo_live.zeckendorf import encode, bitstring
from caslo_lm.corpus.natural import ExactLexicalTokenizer, prepare_document
from caslo_lm.memory.natural_hierarchy import NaturalHierarchyMemory
from caslo_lm.memory.compact_ngram import CompactNGramMemory
from caslo_lm.generation.natural_model import NaturalHierarchicalCASLOModel


FILLER_PATHS = [
    "docs/CONSTRUCTION_SPEC.txt",
    "DERIVATION.md",
    "README.md",
    "results/FINAL_REPORT.md",
    "results/HYPERSCALE_REPORT.md",
    "prompts/CASLO_SYSTEM_PROMPT.md",
    "docs/FAVEL_COWORK_HANDOFF.md",
    "docs/ZECKENDORF_SOURCE_MAP.md",
    "docs/INTEGRATED_ARCHITECTURE.md",
    "PRODUCTION_STATUS.md",
]


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def run(root: Path, target_tokens: int = 1_000_000, max_new_tokens: int = 80,
        anchor_len: int = 31) -> dict:
    source_path = root / "data/alice_sample.txt"
    source_text = source_path.read_text(encoding="utf-8")
    fillers = [(p, (root / p).read_text(encoding="utf-8")) for p in FILLER_PATHS]

    tokenizer = ExactLexicalTokenizer().fit([source_text] + [t for _, t in fillers]).freeze()
    source_doc = prepare_document("alice-source", "Alice source passage", source_text, tokenizer)
    filler_docs = [prepare_document(f"filler-{i}", p, text, tokenizer) for i, (p, text) in enumerate(fillers)]

    hierarchy = NaturalHierarchyMemory(tokenizer, anchor_len=anchor_len)
    local = CompactNGramMemory(max_context=4)
    # Local model sees the natural filler corpus but deliberately not the Alice source.
    # This makes successful Alice continuation attributable to the distant hierarchy path.
    for doc in filler_docs:
        local.observe(doc.token_ids)

    model = NaturalHierarchicalCASLOModel(tokenizer, hierarchy, local, width=2048, temporal_base=32, tail_len=96)

    start = time.perf_counter()
    source_doc_node = model.hierarchy.observe_document(source_doc)
    model.total_physical_value += model._document_weight(source_doc)
    model.context_tokens += source_doc.token_count
    model.tail.extend(source_doc.token_ids[-model.tail.maxlen:])

    # Select the first automatically segmented paragraph long enough to support a visible continuation.
    source_paragraphs = [n for n in hierarchy.nodes.values()
                         if n.instance_id == hierarchy.nodes[source_doc_node].instance_id
                         and n.kind == "paragraph"
                         and (n.content_end - n.content_start) > anchor_len + max_new_tokens]
    if not source_paragraphs:
        raise RuntimeError("no sufficiently long source paragraph")
    target = sorted(source_paragraphs, key=lambda n: n.start_token)[0]
    target_seq = hierarchy.record_tokens(target.node_id)

    filler_instances = 0
    filler_rounds = 0
    while model.context_tokens < target_tokens:
        filler_rounds += 1
        for doc in filler_docs:
            model.observe_document(doc)
            filler_instances += 1
            if model.context_tokens >= target_tokens:
                break
    prime_seconds = time.perf_counter() - start

    prompt_ids = tuple(target_seq[:anchor_len])
    prompt_text = tokenizer.decode(prompt_ids)
    query_ids = model.append_prompt(prompt_text)
    lookup = model.activate_recall(query_ids, prefer=("paragraph", "sentence"))
    if not lookup.found:
        raise AssertionError("natural hierarchy failed to retrieve source paragraph")
    if lookup.node_id != target.node_id:
        raise AssertionError(f"retrieved node {lookup.node_id} not source node {target.node_id}")

    expected = tuple(target_seq[anchor_len:anchor_len + max_new_tokens])
    initial_generation_state = model.fabric.snapshot()
    initial_generation_value = model.total_physical_value
    gen_start = time.perf_counter()
    generated, traces = model.generate(max_new_tokens=len(expected), capture_first=1)
    generation_seconds = time.perf_counter() - gen_start
    generated = tuple(generated)
    generated_text = tokenizer.decode(generated)
    expected_text = tokenizer.decode(expected[:len(generated)])

    exact = generated == expected[:len(generated)]
    expected_final_value = initial_generation_value + sum(model._weight(t) for t in generated)
    exact_physical_replay = model.fabric.snapshot() == encode(expected_final_value)

    # Reconstruct provenance path as human-readable node summaries.
    path_nodes = []
    for nid in lookup.hierarchy_path:
        n = hierarchy.nodes[nid]
        path_nodes.append({
            "node_id": nid,
            "kind": n.kind,
            "address": bitstring(n.address),
            "start_token": n.start_token,
            "end_token": n.end_token,
            "template_id": n.template_id,
        })

    first_trace = traces[0] if traces else None
    result = {
        "experiment": "natural-long-context-cascade-v1",
        "corpus": {
            "source": str(source_path.relative_to(root)),
            "source_sha256": sha256_text(source_text),
            "filler_files": FILLER_PATHS,
            "filler_instances": filler_instances,
            "filler_rounds": filler_rounds,
            "context_tokens_before_query": model.context_tokens - len(query_ids) - len(generated),
            "query_tokens": len(query_ids),
            "vocab_size": tokenizer.vocab_size,
            "prime_seconds": prime_seconds,
            "prime_tokens_per_sec": (model.context_tokens - len(query_ids) - len(generated)) / prime_seconds if prime_seconds else None,
        },
        "hierarchy": hierarchy.stats(),
        "target": {
            "node_id": target.node_id,
            "node_address": bitstring(target.address),
            "kind": target.kind,
            "source_start_token": target.start_token,
            "source_end_token": target.end_token,
            "source_text": hierarchy.record_text(target.node_id),
            "prompt_text": prompt_text,
            "prompt_tokens": list(prompt_ids),
            "lookup": lookup.to_dict(),
            "provenance_path": path_nodes,
        },
        "generation": {
            "max_new_tokens": max_new_tokens,
            "generated_tokens": list(generated),
            "generated_text": generated_text,
            "expected_text": expected_text,
            "exact_source_continuation": exact,
            "generation_seconds": generation_seconds,
            "tokens_per_sec": len(generated) / generation_seconds if generation_seconds else None,
            "initial_state": bitstring(initial_generation_state),
            "final_state": bitstring(model.fabric.snapshot()),
            "physical_replay_exact": exact_physical_replay,
            "trace_steps": len(traces),
            "first_step": first_trace,
        },
        "claims": {
            "natural_text": True,
            "automatic_document_paragraph_sentence_hierarchy": True,
            "source_not_in_local_ngram_memory": True,
            "distant_hierarchy_changed_continuation": bool(exact and lookup.distance and lookup.distance > 1000),
            "fineweb_quality_claim": False,
            "physical_energy_claim": False,
        },
    }
    return result


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--target-tokens", type=int, default=1_000_000)
    ap.add_argument("--max-new-tokens", type=int, default=80)
    ap.add_argument("--anchor-len", type=int, default=31)
    ap.add_argument("--out", default="results/natural_long_context_demo.json")
    args = ap.parse_args()
    root = Path(args.root).resolve()
    result = run(root, args.target_tokens, args.max_new_tokens, args.anchor_len)
    out = root / args.out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({
        "context_tokens": result["corpus"]["context_tokens_before_query"],
        "recall_distance": result["target"]["lookup"]["distance"],
        "generated_text": result["generation"]["generated_text"],
        "exact": result["generation"]["exact_source_continuation"],
        "physical_replay_exact": result["generation"]["physical_replay_exact"],
        "hierarchy": result["hierarchy"],
        "out": str(out),
    }, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
