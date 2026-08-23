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
