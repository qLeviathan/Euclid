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
