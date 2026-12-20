from __future__ import annotations

import argparse
import gc
import json
import os
import resource
import subprocess
import sys
import time
import statistics
from pathlib import Path

from caslo_live.zeckendorf import encode, fib_table, bitstring
from caslo_lm.algebra.ahlbach_three_pass import add_three_pass
from caslo_lm.algebra.sparse_metrics import SparseMetricsCanonicalizer
from caslo_lm.generation.interact import interact_candidate
from caslo_lm.memory.hierarchical import HierarchicalContext

FACT = 512
QUERY = 513
KEY_BASE = 600
TEMPORAL_BASE = 32
WIDTH = 2048


def _token_positions(token_id: int, base: int = TEMPORAL_BASE) -> list[int]:
    return [base + i for i, b in enumerate(encode(int(token_id) + 1)) if b]


def _token_word(token_id: int, base: int = TEMPORAL_BASE) -> tuple[int, ...]:
    p = _token_positions(token_id, base)
    d = [0] * (max(p) + 1)
    for x in p:
        d[x] = 1
    return tuple(d)


def _weights_for(tokens: set[int], width: int = WIDTH) -> dict[int, int]:
    fib = fib_table(width)
    return {t: sum(fib[p] for p in _token_positions(t)) for t in tokens}


def run_worker(n: int, *, block_size: int, fanout: int, fact_count: int,
               physical_sample: int, paper_sample: int) -> dict:
    fixture = Path("data/alice_sample.txt").read_bytes()
    filler = list(fixture) or [32]

    target_key = (KEY_BASE + 7, KEY_BASE + 29)
    target_value = ord("R")
    distractors = [
        ((KEY_BASE + 100 + 2*i, KEY_BASE + 101 + 2*i), 65 + (i % 26))
        for i in range(max(0, fact_count - 1))
    ]

    token_universe = set(filler) | {FACT, QUERY, *target_key, target_value}
    for k, v in distractors:
        token_universe.update(k); token_universe.add(v)
    weights = _weights_for(token_universe)

    h = HierarchicalContext(block_size=block_size, fanout=fanout, local_tail=32)
    total_weight = 0
    fi = 0

    # Keep the target fact near the beginning so recall distance tracks context length.
    prefix = [FACT, target_key[0], target_key[1], target_value]
    for t in prefix:
        h.observe_token(t); total_weight += weights[t]
    h.add_fact(target_key, target_value, position=0)

    # Spread distractor facts through the context.  The target is not repeated.
    reserved_tail = 3  # QUERY, key_a, key_b
    available = max(0, n - len(prefix) - reserved_tail)
    slots = []
    if distractors:
        for i in range(len(distractors)):
            slots.append(((i + 1) * available) // (len(distractors) + 1))
    slot_i = 0
    emitted_middle = 0

    t0 = time.perf_counter()
    while h.total_tokens < n - reserved_tail:
        if slot_i < len(slots) and emitted_middle >= slots[slot_i] and h.total_tokens + 4 <= n - reserved_tail:
            key, val = distractors[slot_i]
            fact_pos = h.total_tokens
            for t in (FACT, key[0], key[1], val):
                h.observe_token(t); total_weight += weights[t]
            h.add_fact(key, val, position=fact_pos)
            slot_i += 1
            emitted_middle += 4
            continue
        t = filler[fi % len(filler)]
        fi += 1
        h.observe_token(t)
        total_weight += weights[t]
        emitted_middle += 1

    for t in (QUERY, target_key[0], target_key[1]):
        h.observe_token(t); total_weight += weights[t]
    ingest_seconds = time.perf_counter() - t0

    if h.total_tokens != n:
        raise AssertionError((h.total_tokens, n))

    # Validate many sparse relations, not just the target.
    validation = [(target_key, target_value)] + distractors[: min(255, len(distractors))]
    validation_failures = 0
    reverse_collisions = 0
    for key, expected in validation:
        rr = h.lookup(key)
        if (not rr.found) or rr.value != expected:
            validation_failures += 1
        if h.lookup(tuple(reversed(key))).found:
            reverse_collisions += 1
    if validation_failures:
        raise AssertionError(f"hierarchical fact validation failures: {validation_failures}")
    if reverse_collisions:
        raise AssertionError(f"ordered-key reversal collisions: {reverse_collisions}")

    lookup = h.lookup(target_key)
    reverse = h.lookup(tuple(reversed(target_key)))
    query_times = []
    for _ in range(1000):
        q0 = time.perf_counter_ns()
        rr = h.lookup(target_key)
        query_times.append(time.perf_counter_ns() - q0)
        if not rr.found or rr.value != target_value:
            raise AssertionError("repeated distant recall failed")
    query_times.sort()
    query_ns = statistics.mean(query_times)
    query_p50_ns = query_times[len(query_times)//2]
    query_p95_ns = query_times[int(len(query_times)*0.95)]

    if not lookup.found or lookup.value != target_value:
        raise AssertionError("distant recall failed")
    if reverse.found:
        raise AssertionError("ordered-key reversal collided")

    canonical_state = encode(total_weight)
    if len(canonical_state) >= WIDTH - 4:
        raise AssertionError("physical state exceeded fabric")

    # Candidate inference uses the same schedule-aware interaction law as the model.
    candidate = interact_candidate(canonical_state, target_value, 1, 2, WIDTH, TEMPORAL_BASE)

    # Bulk physical scaling: start from the exact cumulative physical landing at this
    # context size and process a fixed continuation sample with the metrics-only twin.
    fast = SparseMetricsCanonicalizer(WIDTH)
    fast.load(canonical_state)
    p_rules = p_cycles = p_touched = p_changed = p_frontier = 0
    p0 = time.perf_counter()
    for j in range(physical_sample):
        tok = filler[(fi + j) % len(filler)]
        pos = _token_positions(tok)
        r = fast.inject_positions(pos) if len(pos) > 1 else fast.inject(pos[0], 1)
        p_rules += r.rules
        p_cycles += r.cycles
        p_touched += r.touched
        p_changed += r.changed_bits
        p_frontier = max(p_frontier, r.max_frontier)
    physical_seconds = time.perf_counter() - p0

    # Independent paper baseline over the same checkpoint and continuation prefix.
    paper_state = canonical_state
    paper_windows = paper_rewrites = 0
    a0 = time.perf_counter()
    for j in range(paper_sample):
        tok = filler[(fi + j) % len(filler)]
        paper_state, tr = add_three_pass(paper_state, _token_word(tok), trace=True)
        paper_windows += tr.total_windows
        paper_rewrites += tr.total_rewrites
    paper_seconds = time.perf_counter() - a0

    # Verify the two realizations agree after the common prefix of the sample.
    fast_common = SparseMetricsCanonicalizer(WIDTH)
    fast_common.load(canonical_state)
    for j in range(paper_sample):
        tok = filler[(fi + j) % len(filler)]
        pos = _token_positions(tok)
        fast_common.inject_positions(pos) if len(pos) > 1 else fast_common.inject(pos[0], 1)
    parity = fast_common.snapshot() == paper_state
    if not parity:
        raise AssertionError("paper/frontier checkpoint parity failed")

    st = h.stats()
    rss_kib = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return {
        "context_tokens": n,
        "ingest_seconds": ingest_seconds,
        "ingest_tokens_per_sec": n / max(ingest_seconds, 1e-12),
        "max_rss_mib": rss_kib / 1024.0,
        "hierarchy_nodes": st["nodes"],
        "hierarchy_max_level": st["max_level"],
        "active_context_roots": st["active_roots"],
        "pending_by_level": st["pending_by_level"],
        "facts": st["fact_observations"],
        "recall_correct": True,
        "ordered_reverse_collision": reverse.found,
        "validation_queries": len(validation),
        "validation_failures": validation_failures,
        "reverse_collision_count": reverse_collisions,
        "recall_distance_tokens": lookup.distance,
        "retrieval_nodes_touched": len(lookup.touched_nodes),
        "retrieval_levels_touched": list(lookup.touched_levels),
        "retrieval_mean_ns": query_ns,
        "retrieval_p50_ns": query_p50_ns,
        "retrieval_p95_ns": query_p95_ns,
        "context_to_retrieval_work_ratio": n / max(1, len(lookup.touched_nodes)),
        "canonical_physical_width": len(canonical_state),
        "canonical_active_bits": sum(canonical_state),
        "resolved_token": target_value,
        "resolved_character": chr(target_value),
        "candidate_best_schedule": candidate.best_schedule,
        "candidate_activity_proxy": candidate.activity_proxy,
        "candidate_cycles": candidate.cycles,
        "candidate_rules": candidate.rules,
        "candidate_touched": candidate.touched,
        "physical_sample_tokens": physical_sample,
        "physical_sample_seconds": physical_seconds,
        "physical_tokens_per_sec": physical_sample / max(physical_seconds, 1e-12),
        "physical_avg_rules_per_token": p_rules / max(1, physical_sample),
        "physical_avg_cycles_per_token": p_cycles / max(1, physical_sample),
        "physical_avg_touched_per_token": p_touched / max(1, physical_sample),
        "physical_avg_changed_bits_per_token": p_changed / max(1, physical_sample),
        "physical_max_parallel_frontier": p_frontier,
        "paper_sample_tokens": paper_sample,
        "paper_seconds": paper_seconds,
        "paper_avg_windows_per_token": paper_windows / max(1, paper_sample),
        "paper_avg_rewrites_per_token": paper_rewrites / max(1, paper_sample),
        "paper_frontier_parity": parity,
    }


def parent(args) -> dict:
    sizes = [int(x) for x in args.sizes.split(",") if x.strip()]
    rows = []
    script = Path(__file__).resolve()
    for n in sizes:
        cmd = [
            sys.executable, str(script), "--worker", str(n),
            "--block-size", str(args.block_size), "--fanout", str(args.fanout),
            "--facts", str(args.facts), "--physical-sample", str(args.physical_sample),
            "--paper-sample", str(args.paper_sample),
        ]
        env = dict(os.environ)
        env["PYTHONPATH"] = str(Path(__file__).resolve().parents[1] / "src")
        t0 = time.perf_counter()
        cp = subprocess.run(cmd, cwd=Path(__file__).resolve().parents[1], env=env,
                            text=True, capture_output=True, check=True)
        row = json.loads(cp.stdout)
        row["worker_wall_seconds"] = time.perf_counter() - t0
        rows.append(row)
        print(json.dumps({"completed": n, "row": row}), file=sys.stderr, flush=True)

    slopes = {}
    if len(rows) >= 2:
        first, last = rows[0], rows[-1]
        slopes = {
            "context_growth": last["context_tokens"] / first["context_tokens"],
            "active_root_growth": last["active_context_roots"] / max(1, first["active_context_roots"]),
            "retrieval_touch_growth": last["retrieval_nodes_touched"] / max(1, first["retrieval_nodes_touched"]),
            "physical_cycles_growth": last["physical_avg_cycles_per_token"] / max(1e-12, first["physical_avg_cycles_per_token"]),
            "physical_touched_growth": last["physical_avg_touched_per_token"] / max(1e-12, first["physical_avg_touched_per_token"]),
        }
    result = {
        "experiment": "CASLO hierarchical hyperscale context",
        "note": "Synthetic ordered distant-recall benchmark using Alice bytes as filler; measures structural scaling, not FineWeb language quality.",
        "block_size": args.block_size,
        "fanout": args.fanout,
        "facts_per_context": args.facts,
        "rows": rows,
        "growth_summary": slopes,
    }
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--sizes", default="2048,8192,32768,131072,524288,1048576")
    p.add_argument("--block-size", type=int, default=256)
    p.add_argument("--fanout", type=int, default=16)
    p.add_argument("--facts", type=int, default=64)
    p.add_argument("--physical-sample", type=int, default=2048)
    p.add_argument("--paper-sample", type=int, default=256)
    p.add_argument("--out", default="results/hyperscale_context.json")
    p.add_argument("--worker", type=int)
    args = p.parse_args(argv)
    if args.worker is not None:
        print(json.dumps(run_worker(args.worker, block_size=args.block_size, fanout=args.fanout,
                                    fact_count=args.facts, physical_sample=args.physical_sample,
                                    paper_sample=args.paper_sample)))
        return 0
    result = parent(args)
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
