# CASLO Unified Runtime — production status

## Executable in this runtime

- mathematical/reference Zeckendorf algebra and local physical canonicalizer,
- exact ordered byte-language memory and deterministic generation,
- schedule-aware candidate interaction,
- generation trace/ledger/replay,
- integer PyTorch tensor parity tests on CPU,
- live simulated device, framed CRC trace, audit/replay, browser cascade,
- synthetic long-context structural scaling benchmark.

## Implemented but not executable here

- UART physical-device adapter requires `pyserial`, which is not installed in this runtime.
- RTL source is present, but no `iverilog`, `verilator`, or `yosys` executable is installed, so it is not compiled/synthesized here.
- CUDA tensor acceleration cannot be measured here because installed PyTorch is CPU-only and no GPU is exposed.

## Corpus boundary

The repository contains a streaming reader compatible with local FineWeb-style JSONL/JSONL.GZ text rows. No FineWeb shard is present in the current runtime, so any language demo run here uses the bundled Alice/Gutenberg fixture. This must not be reported as a FineWeb result.

## Claim boundary

Logical activity metrics are scheduling/work proxies. They are not measured joules. A physical energy claim requires RTL switching activity and/or FPGA board power measurements.

## Current most important open theorem

Hierarchical long-range retrieval: show that distant causally relevant language structure at 2K, 8K, 32K, and 128K context can alter correct generation without traversing every previous token, while preserving deterministic replay and reference/tensor/RTL parity.


## Arithmetic literature integration

- Ahlbach et al. three-pass unsigned addition: implemented and differentially tested.
- Three-way software parity (greedy oracle / Ahlbach pass automaton / CASLO frontier): 0 failures in the new randomized width 32/128/512 experiment.
- Public GitHub references cataloged without vendoring external code.
- RTL realization of the Ahlbach bounded-window path: not yet synthesized/simulated in this runtime.

## Hyperscale context update

- `HierarchicalContext` and `HierarchicalCASLOModel` are implemented and tested.
- `SparseMetricsCanonicalizer` is a trace-free bulk-measurement twin differential-tested against the full trace canonicalizer.
- 29/29 repository tests pass in this runtime with `PYTHONPATH=src:.`.
- Longest integrated synthetic ordered-associative context actually executed here: **67,108,864 tokens**.
- Longest dense-fact benchmark: 67,108,864 tokens with 16,384 promoted fact observations; 256 validation relations checked, zero failures and zero reversed-key collisions.
- These are structural/context-scaling results, not FineWeb held-out language-quality results and not physical energy measurements.

## Natural-text culmination update

- Exact lexical tokenizer + automatic document/paragraph/sentence span construction: executable.
- Natural hierarchy memory + exact ordered-anchor retrieval: executable.
- Natural hierarchy candidate merged with local control candidates and committed through schedule-aware Fibbinary physical engine: executable.
- Full repository test suite after integration: **31/31 passed**.
- Largest natural-text exact-anchor run executed here: **64,009,978 lexical context tokens**.
- Generated continuation: 80/80 lexical tokens exactly matched the source continuation.
- Final physical state matched independent additive replay.
- Peak RSS of the 64M run: about **2.19 GiB**; corpus priming about **3.18M lexical tokens/s** in this Python runtime.
- Source passage was observed once and excluded from the local n-gram control; filler was real CASLO prose repeated for distance.
- Claim boundary: this proves exact ordered-span long-distance retrieval and physical integration, not general semantic retrieval, FineWeb held-out quality, or energy savings.

The most important open theorem has therefore narrowed again: derive retrieval keys/relations from natural-language meaning or learned structure rather than exact lexical anchors, then demonstrate held-out FineWeb continuation gains with the same sublinear active-context and parity/replay discipline.

## Structural-semantic long-context status

Implemented: deterministic integer structural-semantic retrieval over deduplicated sentence/paragraph hierarchy templates; unseen-paraphrase retrieval controls; semantic recall cursor; unchanged CASLO candidate interaction/schedule/commit path; semantic State Cascade renderer; CLI/proof-suite integration.

Measured: 4/4 real FineWeb Dataset Viewer paraphrase controls top-1 correct with exact-anchor lookup false. Largest integrated run: 64,003,135 lexical tokens, 72/72 continuation tokens exact, physical replay exact, 4,421,292 provenance nodes, 2,424 semantic records, ~2.49 GiB peak RSS.

Not yet claimed: representative FineWeb shard language quality, general learned semantics, or physical FPGA energy advantage.

## Evidence-first QA status

Implemented in this runtime:

- multi-shard `CorpusRecord` manifest loader for JSON, JSONL and local text shards;
- public FineWeb Dataset Viewer offset-block fetcher for connected environments;
- deterministic question-intent classification;
- structural-semantic evidence retrieval over sentence/paragraph hierarchy;
- extractive answer span/sentence resolution;
- explicit unsupported-data abstention;
- question and answer physical event sourcing through CASLO schedule/canonicalization;
- evidence/shard provenance in every `QAResult`;
- 17/17 curated mixed-source QA controls passing;
- 35/35 repository tests passing after QA integration.

Not yet established:

- representative QA accuracy on large, diverse FineWeb parquet shards;
- learned/general semantic embeddings (none are used now);
- multi-hop composition across independent evidence records;
- abstractive answer generation with clause-level evidence attribution;
- FPGA execution of the full question/answer trace on a physical board.
