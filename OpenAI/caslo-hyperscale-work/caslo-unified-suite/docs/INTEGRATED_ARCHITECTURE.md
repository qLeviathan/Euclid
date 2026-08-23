# Integrated architecture

```
Corpus stream
  -> deterministic byte tokenizer
  -> ordered context/hierarchy observation
  -> CASLO parent-pointer memory nodes (stable Zeckendorf addresses)

Prompt/history
  -> retrieve deepest reachable ordered memory structure
  -> enumerate candidate continuations
  -> candidate token -> sparse Fibbinary delta
  -> simulate legal arrival schedules against canonical N
  -> deterministic structural resolver
  -> chosen schedule + delta
  -> canonical split/carry relaxation
  -> commit N'
  -> generation trace + low-level physical trace
  -> replay/audit
```

## Semantic vs physical state

The integrated repository intentionally does not identify the entire language history with one commutative additive register. `N` is the current canonical physical condition. Ordered memory/provenance is a separate exact structure. Stable memory node IDs are exposed as Zeckendorf addresses so the address relation remains available to tensor/FPGA layers without discarding order.

## Live FPGA path

Reference/tensor model chooses a continuation and legal schedule from the current shadow state. The command is sent to the device. The FPGA canonicalizer emits rule firings through the existing binary trace protocol. Device trace is authoritative for physical execution; host replay checks parity against the mathematical expected state.

## What is implemented now

- byte tokenizer and streaming local/FineWeb-style JSONL reader,
- exact ordered context memory,
- deterministic retrieval and generation,
- Fibbinary candidate interaction and schedule comparison,
- exact generation replay,
- integer tensor Zeckendorf/fold/resolution primitives,
- live simulator/UART trace harness and browser cascade,
- semantic serial RTL canonicalizer source plus trace/UART infrastructure.

## What remains experimental/open

- long-range hierarchical memory beyond bounded suffix context,
- corpus-scale FineWeb ingestion in this runtime (no shard is present),
- arbitrary-width packed tensor kernel beyond int64,
- RTL compile/simulation parity in a runtime with an HDL compiler,
- physical FPGA capture and power measurement.
