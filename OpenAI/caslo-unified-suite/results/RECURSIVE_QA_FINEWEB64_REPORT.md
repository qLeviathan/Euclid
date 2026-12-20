# CASLO FineWeb Runtime Expansion + Recursive Multi-Evidence QA

## Result

The FineWeb evidence surface available inside this runtime was expanded from **14 records / 4 logical shards** to **64 records / 9 logical shards**. The 50 added records are short provenance-preserving summaries derived from visible `HuggingFaceFW/fineweb` `sample-100BT` Dataset Viewer snippets; they are not downloaded raw parquet shards.

The expanded corpus produced:

- 3,006 lexical corpus tokens
- 64 document templates
- 209 hierarchy nodes
- 145 semantic sentence/paragraph records
- roughly 1K lexical vocabulary entries after benchmark questions
- about 115 MiB peak process RSS in the measured benchmark

The new Magic School Bus polymer-kit fact was explicitly unsupported in the 14-record baseline and supported after expansion, returning `20`.

## Recursive compositional benchmark

Four cross-shard numeric constructions were tested. All **4/4** were supported and produced the expected novel relation sentence:

1. Nuclear Security Summit nations vs polymer-kit experiments: `47` vs `20` -> difference `27`.
2. Ewatches advertised discount vs cancer-death risk reduction: `90` vs `20` -> difference `70`.
3. MicroCenter coupon dollars vs Rollins adult admission dollars: `15` vs `7` -> difference `8`.
4. Pedrosa points behind Lorenzo vs Daniel Beard age at elbow injury: `13` vs `12` -> difference `1`.

This is a curated mechanism benchmark, not a general QA accuracy score.

## Main state-space construction

Evidence leaf A:

```text
47 nations
Zeckendorf bits: 10100000
shard: fineweb-viewer-preview-news
```

Evidence leaf B:

```text
20 experiments
Zeckendorf bits: 101010
shard: fineweb-runtime-science_health
```

The ordered evidence pair was composed with `fold_ordered`, producing semantic structural id `9496` and a traceable physical fold.

CASLO then ran two coupled recursive canonical states:

```text
C_(k+1) = Can(C_k + F2)   # comparison cursor
D_(k+1) = Can(D_k + F2)   # difference accumulator
```

Initial state:

```text
C0 = 101010 = 20
D0 = 0      = 0
```

Final state after exactly 27 recursive transitions:

```text
C27 = 10100000 = 47
D27 = 1001001  = 27
```

The relation is therefore present as canonical bit state, rather than only as a Python subtraction result.

Measured recursive work:

- comparison cursor: 28 rewrite rules, 28 simulated cycles, 73 touched-position sum
- difference accumulator: 24 rewrite rules, 24 simulated cycles, 65 touched-position sum

An independent batch confluence control injected `27*F2` into the canonical state for 20. It also landed at canonical 47 (`10100000`) with 41 rewrite rules and 35 cycles. The semantic landing equality passed.

Do not compare the recursive touched-position sum directly with the batch unique touched-position count as if they were energy. These are logical activity diagnostics, not power or joules.

## New answer

The system rendered a sentence not present in either source evidence:

```text
Nations at the nuclear security summit is larger: 47 versus 20, a difference of 27.
```

The answer itself was recursively committed through CASLO's schedule-aware Fibbinary transition primitive:

- 32 lexical tokens
- 86 rewrite rules
- 79 simulated cycles
- 216 touched-position sum

A differential test verifies that the recursive function-call implementation and an ordinary iterative token loop produce the **same intermediate canonical state after every answer token**.

## Test status

The repository now passes **39/39 tests** in this runtime, including:

- recursive difference accumulator correctness
- recursive vs batch semantic confluence
- recursive answer token commit vs iterative commit parity
- all pre-existing algebra, hierarchy, QA, semantic, tensor-reference and live-harness tests

## What this proves

It proves that CASLO can, for the tested numeric relation grammar:

1. retrieve two facts from independent corpus records/shards;
2. represent each quantity canonically in Fibbinary bits;
3. preserve ordered evidence composition;
4. derive a new relation through recursive canonical state transitions;
5. preserve the derived difference as its own canonical bit state;
6. construct a novel evidence-grounded answer;
7. recursively commit the answer through the same physical candidate/schedule/canonicalizer interface used elsewhere in CASLO.

## What it does not prove

- The 50 new records are viewer-derived summaries, not raw FineWeb parquet documents.
- Four curated comparisons do not establish general QA accuracy.
- Recursive unit stepping is intentionally transparent, not an efficient subtraction algorithm.
- Logical rewrite/touch/cycle counts are not energy measurements.
- RTL/physical FPGA parity for this recursive composition has not yet been captured.

## Next falsifiable theorem

Replace the fixed numeric comparison grammar with recursive heterogeneous relation composition. Example target:

```text
question
  -> retrieve entity relation A
  -> retrieve time/location relation B
  -> recursively combine compatible evidence states
  -> reject contradictions
  -> construct multiple answer clauses
  -> attach each clause to its evidence sub-DAG
  -> commit generated answer through the Fibbinary fabric
```

At the same time, move from viewer-derived summaries to real streamed FineWeb parquet rows on a connected machine, keeping the same `CorpusRecord` and state-transition contracts.

## Reproduction

```bash
export PYTHONPATH=src:.
pytest -q
python -m caslo_lm.cli recursive-qa-bench \
  --manifest data/fineweb_runtime64_manifest.json \
  --out results/recursive_qa_fineweb64.json

python -m caslo_lm.cli recursive-qa \
  --manifest data/fineweb_runtime64_manifest.json \
  --question "Which number is larger: nations at the Nuclear Security Summit or experiments in the Magic School Bus polymer science kit, and by how many?"
```
