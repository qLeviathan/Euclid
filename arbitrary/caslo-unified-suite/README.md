# CASLO M-2C+ — Three-Domain Runtime

This branch integrates the 2026-08-25 M-2 calibration into the full CASLO design. The frozen M-2 live-first resolver remains an immutable control; M-2C+ adds a DOCSEP-aware exact corpus pack and an executable structural/typed/proof domain.

Core commands:

```bash
export PYTHONPATH=src:.

# Build the exact reference corpus pack
python scripts/build_m2cplus_pack.py \
  --manifest data/fineweb_runtime84_manifest.json \
  --out artifacts/m2cplus_reference_pack

# Run the complete cross-lab calibration
python -m experiments.m2cplus_calibration

# Ask a proof-backed question
python scripts/m2cplus_ask.py \
  --question "What did Knox College host in the Lincoln-Douglas story, when did it honor Lincoln, and who directs its Lincoln Studies Center?"

# Compare frozen M-2 with the new arbitration experiment
python scripts/m2cplus_free_run.py --prompt "your prompt" --max-new 256
```

Read these first:

- `docs/M2C_PLUS_ARCHITECTURE.md`
- `docs/ORACLE_VALIDATION.md`
- `results/M2C_PLUS_REPORT.md`
- `prompts/CASLO_SYSTEM_PROMPT_M2CPLUS.md`
- `CURRENT.yaml`

The reference FM builder in this branch is deliberately an independent differential instrument. The estate's measured bit-plane FM implementation remains the compact scaling path for 10BT/full-FineWeb. Source text is not duplicated into the compiled pack.

---

# CASLO Unified Language Runtime

An executable integration of the CASLO mathematical language reference, integer tensor realization, live Fibbinary/FPGA trace harness, deterministic audit/replay, and RTL source.

The repository follows `docs/CONSTRUCTION_SPEC.txt`: one language-generating law, realized at mathematical/reference, tensor, and FPGA layers. `CURRENT.yaml` identifies which files are authoritative and exactly which parity claims are currently supported.

## Fastest complete demo

```bash
cd caslo-unified-suite
export PYTHONPATH=src
python -m pytest -q
python -m caslo_lm.cli demo --corpus data/alice_sample.txt --prompt "Alice " --max-new 64
python -m caslo_lm.cli tensor-bench --batch 10000 --width 32
python -m caslo_live.cli simulate --events 32 --out artifacts/live_demo.ndjson
python -m caslo_live.cli verify artifacts/live_demo.ndjson
```

For the live State Cascade UI:

```bash
PYTHONPATH=src python -m caslo_live.cli serve --mode sim --port 8765
```

Then open `http://127.0.0.1:8765`.

## Core model law

```text
FineWeb/local corpus observation
  -> deterministic byte tokens
  -> exact ordered CASLO memory nodes
  -> context retrieval
  -> candidate continuations
  -> Fibbinary candidate delta interaction
  -> legal schedule comparison
  -> deterministic structural resolution
  -> canonical split/carry commit
  -> emitted token
  -> recursive next state
  -> append-only trace / exact replay
```

The current resolver is deterministic and non-sampling: deepest structural context, then observed support, then lower logical stabilization activity/cycles, then token ID as a final total-order tiebreak.

## Important representation result

The physical canonical landing state `N` is **not** treated as a lossless encoding of arbitrary ordered language history. Additive Zeckendorf state is commutative. Order/provenance lives in exact structural memory (parent-pointer nodes with stable CASLO/Zeckendorf addresses), while Fibbinary `N` and delta/schedule represent the physical transition substrate.


## Arithmetic source integration

`docs/ZECKENDORF_SOURCE_MAP.md` maps the primary Zeckendorf paper and public implementation references into the project. The repository now includes an independent implementation of the Ahlbach–Usatine–Frougny–Pippenger three-pass addition automaton in `src/caslo_lm/algebra/ahlbach_three_pass.py`. It is used as a third arithmetic realization for differential proof:

```text
greedy Zeckendorf oracle == Ahlbach three-pass addition == CASLO local frontier canonicalizer
```

Run the dedicated comparison with:

```bash
PYTHONPATH=src python experiments/paper_arithmetic_parity.py --trials 1000 --widths 32 128 512
```

## FineWeb ingestion

Supply a local FineWeb-style JSONL or JSONL.GZ shard containing a `text` field:

```bash
PYTHONPATH=src python -m caslo_lm.cli ingest path/to/fineweb.jsonl.gz --max-context 16 --out results/fineweb_memory.json
```

Ingestion is streaming. The current runtime does not contain a FineWeb shard, so bundled demos use `data/alice_sample.txt` and are not labeled FineWeb results.

## Tensor realization

PyTorch integer tensor primitives live in `src/caslo_lm/tensor/`. The installed runtime is CPU-only; current kernels use int64 and therefore are not yet the final arbitrary-width 2048-bit packed implementation.

## FPGA/live realization

The existing `caslo_live` package provides:

- simulated and UART device transports,
- CRC-framed trace protocol,
- append-only audit chain,
- deterministic physical replay,
- FastAPI/WebSocket State Cascade UI,
- SystemVerilog trace/UART infrastructure.

`rtl/caslo_lm_canonicalizer.sv` adds a serial semantic canonicalizer derived directly from the local recurrence. Connect its rule events to the trace tap, then run shared golden vectors through an HDL simulator before asserting RTL parity.

## Project operating prompt

`prompts/CASLO_SYSTEM_PROMPT.md` is the system prompt for continuing this build with an AI engineering runtime. It explains the semantic separation, proof discipline, parity requirements, known counterexamples, and exact workflow used to construct this repository.

## Status and proof chain

- `CURRENT.yaml` — authoritative implementations and current status.
- `DERIVATION.md` — Euclidean definition/necessity/construction/proposition/counterexample chain.
- `PRODUCTION_STATUS.md` — what is executable here vs pending hardware/tooling.
- `results/FINAL_REPORT.md` — generated evidence from this runtime.
- `legacy/` — earlier exploratory prototype scripts/results retained as historical evidence, not authoritative modules.

## Physical UART

On a machine with `pyserial`:

```bash
pip install -e '.[live]'
caslo-live serve --mode uart --device /dev/ttyUSB0 --baud 3000000
```

The host command now includes the selected schedule (`simultaneous`, `low_to_high`, or `high_to_low`). Board RX logic must implement that command contract before schedule-aware physical runs are valid.

## Hyperscale hierarchical context

The runtime now contains a streaming hierarchical context realization in `src/caslo_lm/memory/hierarchical.py` and an integrated `HierarchicalCASLOModel` in `src/caslo_lm/generation/long_model.py`.  The live suffix remains bounded while completed spans are promoted through a fanout hierarchy; sparse ordered relations are carried in summary nodes and the full token stream belongs in the external trace/corpus.

Run the reproducible scaling ladder with:

```bash
PYTHONPATH=src:. python -m caslo_lm.cli hyperscale \
  --sizes 2048,8192,32768,131072,1048576,16777216,67108864 \
  --facts 64 \
  --out results/hyperscale_context.json
```

This runtime verified a synthetic ordered associative dependency at 67,108,864 tokens.  The integrated model retained a bounded live tail, retrieved the distant relation through four level-4 context roots, resolved the expected next token, and committed it through the evidence-grade schedule-aware canonicalizer.  This is a structural long-context result, **not** a claim of 64M-token held-out FineWeb language quality.  `results/HYPERSCALE_REPORT.md` gives the measurements and limits.

## Natural-text long-context culmination

The current runtime also contains an automatically segmented document → paragraph → sentence hierarchy for exact natural-text span recall. The source Alice paragraph is observed once, excluded from the local n-gram control, separated from the query by real CASLO prose, and then recovered through the hierarchy. Each emitted continuation token still goes through ordinary candidate interaction, legal schedule comparison, canonical commit, and trace emission.

The same experiment passed at 1M, 8M, 32M, and **64,009,978 lexical context tokens**; the 64M run generated 80 exact source-continuation tokens and independently replayed the final Fibbinary state. This is an exact ordered-anchor retrieval result, **not** held-out FineWeb quality or general semantic/paraphrase retrieval.

```bash
PYTHONPATH=src:. python -m caslo_lm.cli natural-demo \
  --target-tokens 64000000 --max-new 80 \
  --out results/natural_long_context_demo_64m.json

PYTHONPATH=src:. python experiments/render_natural_cascade.py \
  results/natural_long_context_demo_64m.json \
  --svg docs/CASLO_STATE_CASCADE_64M.svg \
  --html artifacts/CASLO_NATURAL_64M_DEMO.html
```

Read `results/NATURAL_LONG_CONTEXT_REPORT.md` and `docs/STATEFLOW_COMPLETE.md`. The complete stateflow is rendered in `docs/CASLO_COMPLETE_STATEFLOW_VERTICAL.svg`; the measured candidate cascades are in `docs/CASLO_STATE_CASCADE_64M.svg`; the interactive artifact is `artifacts/CASLO_NATURAL_64M_DEMO.html`.

## Structural-semantic FineWeb retrieval

The next retrieval tier removes exact-prefix dependence. `StructuralSemanticIndex` derives integer-only evidence from normalized content terms, named spans, numeric relations, adjacent content pairs, and relative term order. Candidate discovery is inverted-index based and generation still enters the unchanged CASLO candidate/schedule/commit path.

Measured in this runtime using four real `HuggingFaceFW/fineweb` Dataset Viewer records held out from the local n-gram control:

- all four unseen paraphrase queries retrieved the correct FineWeb template at top-1;
- exact-anchor lookup failed for all four queries;
- the main motorcycle query recalled source token 0 after 64,003,135 lexical tokens;
- the full 72-token remainder of the source paragraph generated exactly;
- physical replay was exact;
- the 64M run built 4,421,292 provenance nodes while the deduplicated semantic search surface contained 2,424 unique sentence/paragraph records.

Run:

```bash
# Release packages do not redistribute the source rows; materialize them locally.
python scripts/fetch_fineweb_viewer_fixture.py

PYTHONPATH=src:. python -m caslo_lm.cli semantic-demo \
  --target-tokens 1000000 --max-new 72 \
  --out results/semantic_fineweb_long_context.json
```

The complete semantic stateflow is `docs/STATEFLOW_SEMANTIC_FINEWEB.md` / `docs/CASLO_SEMANTIC_STATEFLOW.svg`. The measured first-token physical comparison is `docs/CASLO_SEMANTIC_CASCADE_64M.svg`, with an interactive version in `artifacts/CASLO_SEMANTIC_64M_DEMO.html`.

This is a paraphrase/structural retrieval theorem using real FineWeb examples, not a representative full-shard FineWeb quality benchmark and not an embedding-based semantic model.

## Evidence-first multi-shard question answering

CASLO memory can now be queried directly through `CASLOQuestionAnswerer`. The initial QA theorem is intentionally extractive: retrieve sentence/paragraph evidence, classify question type, select a supported span/sentence, abstain when evidence is insufficient, then event-source both question and answer through the same schedule-aware Fibbinary fabric.

Current runtime benchmark:

- **10 logical shards** / **20 records** in `data/qa_available_manifest.json`;
- cached raw FineWeb viewer records plus small clearly-labeled viewer-derived preview summaries and independent CASLO reports/docs;
- **17/17 curated QA controls passed**;
- unsupported control correctly returned `Not supported by indexed data.`;
- question and answer tokens both produce physical schedule/canonicalization traces;
- complete repository status after QA integration: **35/35 tests passing**.

Ask one question:

```bash
PYTHONPATH=src:. python -m caslo_lm.cli qa \
  --manifest data/qa_available_manifest.json \
  --question 'How many hierarchy nodes were used in the 67 million token run?'
```

Expected evidence-grounded answer:

```text
279,620
```

Interactive shell:

```bash
PYTHONPATH=src:. python scripts/qa_shell.py
```

Benchmark:

```bash
PYTHONPATH=src:. python -m caslo_lm.cli qa-bench \
  --out results/qa/available_data_qa.json
```

For broader FineWeb diversity on a connected machine, materialize independent Viewer offset blocks:

```bash
python scripts/fetch_fineweb_viewer_shards.py \
  --blocks '0:100,100000:100,1000000:100,10000000:100,100000000:100,1000000000:100'
```

These are explicitly **Viewer sampling shards**, not physical parquet shards. Full parquet ingestion should preprocess rows into the same `CorpusRecord`/JSONL contract so the QA/retrieval semantics remain unchanged.

Read `docs/QA_ARCHITECTURE.md`, `docs/QA_MULTISHARD_PLAN.md`, and `docs/CASLO_QA_STATEFLOW.svg`. The interactive QA proof surface is `artifacts/CASLO_QA_AVAILABLE_DATA_DEMO.html`.

## Recursive multi-evidence QA

The current runtime contains a narrow but fully traced answer-construction theorem. It retrieves two numeric facts from independent corpus shards, preserves their ordered evidence relation, constructs the numeric difference through recursive canonical Fibbinary state transitions, renders a novel answer, and recursively commits that answer through the normal CASLO schedule/canonicalizer path.

```bash
export PYTHONPATH=src:.
python -m caslo_lm.cli recursive-qa-bench \
  --manifest data/fineweb_runtime64_manifest.json \
  --out results/recursive_qa_fineweb64.json

python -m caslo_lm.cli recursive-qa \
  --manifest data/fineweb_runtime64_manifest.json \
  --question "Which number is larger: nations at the Nuclear Security Summit or experiments in the Magic School Bus polymer science kit, and by how many?"
```

Read `results/RECURSIVE_QA_FINEWEB64_REPORT.md` and `docs/STATEFLOW_RECURSIVE_QA.md`. Open `artifacts/CASLO_RECURSIVE_QA_DEMO.html` to inspect the 27-step bit-state recursion interactively.

## Typed recursive relation composition — runtime-84

The QA system now builds a typed evidence graph over the runtime corpus and recursively composes multi-hop, branched, corroborated, intersected, and typed+numeric proofs. The runtime corpus is **84 distinct records across 10 logical shards**, producing **484 typed/provenance relations**.

```bash
export PYTHONPATH=src:.
python -m caslo_lm.cli typed-qa-bench \
  --manifest data/fineweb_runtime84_manifest.json \
  --out results/typed_relation_fineweb84.json

python -m caslo_lm.cli typed-qa \
  --manifest data/fineweb_runtime84_manifest.json \
  --question "What did Knox College host in the Lincoln-Douglas story, when did it honor Lincoln, and who directs its Lincoln Studies Center?"
```

A scaling counterexample was found and fixed: recursively Cantor-pairing full relation IDs caused unbounded address growth. Typed reasoning now uses a compact canonical proof-node address plus exact parent-pointer provenance. This preserves order while keeping the address small enough for a fixed physical fabric.

Read `results/TYPED_RELATION_FINEWEB84_REPORT.md`, `docs/STATEFLOW_TYPED_RELATION_QA.md`, and open `docs/CASLO_TYPED_RELATION_STATEFLOW.png` for the text-rich measured stateflow.

## Monolithic control plane (v0.12)

The current research/deployment entrypoint is now `caslo.py`:

```bash
python caslo.py build --config configs/monolith.json
python caslo.py math --model models/caslo_default --all
python caslo.py ask --model models/caslo_default --question "What did Knox College host in the Lincoln-Douglas story, when did it honor Lincoln, and who directs its Lincoln Studies Center?"
python caslo.py serve --model models/caslo_default --transport unix --socket /tmp/caslo.sock --no-source-records
python caslo.py fpga-plan --config configs/monolith.json
```

The config controls corpus sources, lexical-vs-byte tokenization, context/order policy,
recursive reasoning limits/mode, generation policy, mmap persistence, serving, and FPGA
candidate batching. FineWeb remains the default corpus fixture, but the loader now accepts
mixed local/Hugging-Face-compatible sources under the same `CorpusRecord` contract.

See `docs/MONOLITHIC_RUNTIME.md`, `docs/LOW_LATENCY_FPGA_INFRA.md`, and
`results/MONOLITHIC_RUNTIME_REPORT.md`.
