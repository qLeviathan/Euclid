# CASLO Hyperscale Context Report

## Result

The runtime now executes a streaming hierarchical CASLO context construction and a schedule-aware generated step without retaining the full prompt as an in-memory token list. The largest run completed in this environment was **67,108,864 context tokens (64 Mi tokens)**. The test relation was inserted at the beginning of the context and queried at the end. The generated next token was correct.

This is a **synthetic ordered-associative long-context result**, not a held-out FineWeb quality result and not a physical-energy measurement. Alice/Gutenberg bytes were used as filler so the stream is nontrivial and reproducible.

## Fixed 64-relation context scaling

| Context tokens | Hierarchy nodes | Active roots | Roots touched | Mean lookup | Peak RSS | Physical width | Avg cycles/token | Avg touched/token |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2,048 | 8 | 8 | 8 | 2.91 µs | 109.7 MiB | 58 | 3.81 | 11.07 |
| 131,072 | 546 | 2 | 2 | 2.63 µs | 109.8 MiB | 66 | 3.82 | 10.95 |
| 1,048,576 | 4,369 | 1 | 1 | 2.74 µs | 110.9 MiB | 70 | 3.82 | 10.91 |
| 16,777,216 | 69,905 | 1 | 1 | 2.98 µs | 134.4 MiB | 76 | 3.86 | 11.10 |
| 67,108,864 | 279,620 | 4 | 4 | 3.29 µs | 200.9 MiB | 79 | 3.81 | 10.81 |

All 64 stored ordered relations were validated at every fixed-fact scale. Reversed key order produced zero collisions. The 67M-token lookup touched four level-4 roots; it did not scan the intervening token history.

## Dense relation control

| Context | Promoted facts | Validation queries | Failures | Reverse collisions | Mean lookup | Peak RSS |
|---:|---:|---:|---:|---:|---:|---:|
| 1,048,576 | 256 | 256 | 0 | 0 | 2.78 µs | 110.9 MiB |
| 16,777,216 | 4,096 | 256 | 0 | 0 | 3.08 µs | 138.0 MiB |
| 67,108,864 | 16,384 | 256 | 0 | 0 | 4.00 µs | 217.6 MiB |

At 67,108,864 tokens with 16,384 promoted fact observations, 256 relations were explicitly re-queried with zero failures and zero reversed-key collisions. This control shows the 64M result is not dependent on having only a handful of associative entries.

## Fully integrated HierarchicalCASLOModel run

- Context primed: **67,108,864 tokens**
- Prime throughput: **1,985,284 tokens/s** in Python
- Peak RSS: **199.5 MiB**
- Full-history Python token list retained: **no**; bounded live tail held **6 tokens** at generation time
- Hierarchy nodes: **279,620**
- Distant relation touched: **4 roots**
- Recall distance: **67,108,864 tokens**
- Generated next token: **82 (`R`)**
- Retrieval source: **hierarchy**
- Schedule selected: **low_to_high**
- Evidence-grade generated commit: **7 rules, 7 cycles, 13 touched positions**
- Generated-step wall time: **18.09 ms**

## What scaled and what did not

The experiment separates three costs. **Context ingestion/hierarchy construction** remained roughly linear in tokens and around 3–4 million tokens/s in the lean component benchmark. **Retrieval work** depended on the number of active hierarchy roots, not on the number of intervening tokens; the tested tree kept this to 1–8 roots. **Physical candidate transition work** stayed near six local rewrites, 3.7–3.9 simulated cycles, and about eleven touched positions per sampled token across the scale ladder. The canonical accumulated landing grew from 58 to 79 active Fibonacci positions of width while context grew by 32,768× from 2K to 67M.

The Ahlbach three-pass implementation remained exactly parity-equal to the sparse frontier realization over the checkpoint samples. Its reported window visits use the trimmed active software word, not a physically instantiated full 2048-wide network, so they must not be interpreted as FPGA switching counts.

## Why this is not yet a 64M FineWeb model

The long-range relation in this test is explicitly promoted by a small ordered associative grammar. We have therefore proved a mechanism: a distant structured observation can alter the resolved next token without scanning the whole context. We have **not** yet proved that sentence/paragraph/document relations learned automatically from FineWeb can be compressed into similarly sparse summaries while preserving held-out language accuracy. That is now the principal model theorem.

## Reproduction

```bash
export PYTHONPATH=src:.
pytest -q
python -m caslo_lm.cli hyperscale \
  --sizes 2048,8192,32768,131072,1048576,16777216,67108864 \
  --facts 64 \
  --out results/hyperscale_context.json
```

For a denser associative control, increase `--facts`. For natural-language scaling, mount a FineWeb shard and replace the synthetic relation extractor with the derived sentence/paragraph/document promotion law before interpreting results as language quality.
