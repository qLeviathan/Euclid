# Favel / Cowork handoff — CASLO full AI + FPGA proof surface

## Goal

Run and extend the **existing CASLO unified suite**, not a clean-room rewrite. The deliverable is one deterministic language model whose mathematical/reference, integer-tensor, and FPGA paths are explicitly comparable, with the **CASLO State Cascade** as the main observability surface.

## New arithmetic source requirement

Use `docs/ZECKENDORF_SOURCE_MAP.md` and `sources/external_sources.yaml` before changing canonical arithmetic.

There are now three arithmetic comparison points:

1. greedy Zeckendorf value oracle,
2. Ahlbach–Usatine–Frougny–Pippenger three-pass finite automaton,
3. CASLO sparse local frontier canonicalizer.

The build currently proves these agree on the included randomized addition suite. Preserve that equality.

Do not replace the event-driven CASLO canonicalizer with the paper implementation. Treat them as two physically different realizations of the same arithmetic semantics:

- **Ahlbach path:** deterministic full-width passes; hardware-friendly bounded windows; known asymptotic circuit result.
- **CASLO frontier path:** sparse activation; schedule-sensitive realization cost; exact causal trace.

The hardware experiment is to compare them under identical inputs.

## Primary visual — CASLO State Cascade

Every generated token should expose a live cascade:

- X axis: Fibonacci positions `F2..Fn`.
- Y axis: stabilization cycle.
- Injection row: token delta / Zeckendorf-active positions.
- Rewrite marks: split, carry/fusion, window rewrite, commit.
- Thickness/intensity: logical activity proxy (never label as joules without physical measurement).
- Bottom row: settled canonical state.

Candidate view: show several possible next tokens side by side, including language support, schedule, touched nodes, rewrites, cycles, and final canonical state.

Hierarchy view: synchronize character/token/sequence/sentence/paragraph/document provenance with the physical cascade. Selecting a semantic node highlights its physical events and vice versa.

## FineWeb AI run

Use the existing streaming corpus pipeline. Do not load all FineWeb in RAM.

Required progression:

1. local fixture smoke test,
2. 10K FineWeb tokens,
3. 100K,
4. 1M,
5. 10M as resources permit.

For every run persist:

- source/revision/shard IDs,
- deterministic tokenizer identity,
- tokens ingested,
- vocabulary/address mapping,
- context scale,
- hierarchy configuration,
- memory footprint,
- retrieval metrics,
- generation metrics,
- physical logical-activity metrics.

## Hardware/software/AI hybrid boundary

The roles must remain explicit:

### AI / semantic layer
- corpus observation,
- ordered/hierarchical memory,
- context construction,
- retrieval,
- candidate set,
- deterministic resolution law.

### Physical arithmetic layer
- candidate delta injection,
- canonicalization,
- scheduling,
- state commit,
- trace generation.

### Host software layer
- corpus streaming,
- tokenizer initially,
- persistence,
- visualization,
- audit/replay,
- parity checking,
- UART/USB/Ethernet transport.

### FPGA layer
- Fibbinary state register,
- bounded-window and/or sparse frontier arithmetic engines,
- scheduler,
- state commit,
- physical trace tap.

The host must never invent FPGA rewrite events.

## Required FPGA comparison

Implement or simulate both arithmetic engines against shared vectors:

```text
reference greedy oracle
       ==
Ahlbach three-pass engine
       ==
CASLO sparse-frontier engine
       ==
RTL
       ==
physical FPGA trace (when attached)
```

Measure separately:

- allocated LUT/FF/BRAM,
- logically active nodes,
- bit/register toggles,
- memory touches,
- propagation depth,
- cycles,
- candidate parallelism,
- eventual board power.

## Immediate commands

```bash
export PYTHONPATH=src:.
pytest -q
python experiments/paper_arithmetic_parity.py --trials 1000 --widths 32 128 512
python -m caslo_lm.cli demo --corpus data/alice_sample.txt --prompt "Alice " --max-new 64
python -m caslo_live.cli serve --mode sim --port 8765
```

## Acceptance gate

Do not report a CASLO energy advantage from software activity proxies alone.

A valid hardware claim eventually requires:

1. semantic parity,
2. RTL parity,
3. physical FPGA trace parity,
4. switching/power evidence under matched workloads,
5. comparison to a matched conventional baseline.

Until then, report the narrower demonstrated result: schedule and realization path can change measured logical work while canonical semantic state remains invariant on tested cases.

## Hyperscale context layer (current runtime evidence)

The repository now includes `HierarchicalContext`, `HierarchicalCASLOModel`, and a differential-tested trace-free metrics canonicalizer for bulk scale experiments. Do not increase the old suffix-trie `max_context` to simulate long context. Use the hierarchy.

Reproduce the scale ladder:

```bash
export PYTHONPATH=src:.
python -m caslo_lm.cli hyperscale \
  --sizes 2048,8192,32768,131072,1048576,16777216,67108864 \
  --facts 64 \
  --out results/hyperscale_context.json
```

Current measured result: a synthetic ordered-associative relation at the beginning of a 67,108,864-token prompt changed the correct generated next token at the end while retrieval touched four level-4 roots. The fully integrated long-context model retained a bounded six-token live tail and committed the generated token through the schedule-aware canonicalizer. This is a mechanism/scaling proof only; do not label it 64M-token FineWeb quality.

The next Cowork task is to replace explicit associative-marker promotion with corpus-derived hierarchy promotion: sentence, paragraph, document, entity/key-value and repeated-structure relations learned from FineWeb. Preserve the same measurement surface: active hierarchy nodes, memory objects touched, candidate set, physical interaction cost, exact replay, and failure stage.


## Natural-text State Cascade milestone

The repository now includes a measured natural-text example up to **64,009,978 lexical context tokens**. Use it as the visual/architectural reference before swapping in FineWeb:

```bash
PYTHONPATH=src:. python -m caslo_lm.cli natural-demo --target-tokens 64000000 --max-new 80 --out results/natural_long_context_demo_64m.json
PYTHONPATH=src:. python experiments/render_natural_cascade.py results/natural_long_context_demo_64m.json --svg docs/CASLO_STATE_CASCADE_64M.svg --html artifacts/CASLO_NATURAL_64M_DEMO.html
```

The source passage occurs only once and is excluded from the local n-gram control. The exact ordered hierarchy retrieves it at the end; all generated continuation tokens then execute through the physical CASLO engine. Read `docs/STATEFLOW_COMPLETE.md` for every data object/function.

Next Cowork/Favel task: replace exact anchor retrieval with corpus-derived semantic/structural relation extraction on a real FineWeb shard, but keep the exact same proof surface and candidate/FPGA interfaces. A result is not acceptable unless it reports retrieval source, hierarchy path, competing local candidates, schedule outcomes, physical trace, replay identity, and claim boundary.
