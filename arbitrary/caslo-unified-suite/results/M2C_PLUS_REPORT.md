# CASLO M-2C+ calibration report

## Verdict

**Pack/oracle integration: PASS.**  The DOCSEP-aware bidirectional exact substrate matches an independent explicit context oracle on every tested context in the runtime fixture, and novelty membership is exact.

**Three-domain typed/proof generation: PASS on the eight curated mechanism controls.**  Each supported question emits the recursively constructed answer exactly through the same schedule-aware Fibonacci transition primitive.

**Unconstrained free-run arbitration: still OPEN.**  Removing unconditional live priority and opening hierarchy paths increases explored state space, but 5/6 small calibration prompts still eventually repeat under both new laws. The new laws are therefore experiments against frozen M-2, not a solved resolver.

## Data source

`data/fineweb_runtime84_manifest.json`

- 84 records
- 10 logical shards
- 3,584 lexical tokens under this release's exact lexical fixture tokenizer
- 484 typed/provenance relations
- 49 predicates

These viewer-derived/runtime records are a mechanism fixture. They are not the estate's 419M-token tape and are not raw full-FineWeb parquet.

## Exact corpus pack

Reference pack build:

- DOCSEP inserted between every document
- forward FM index
- reverse FM index
- document starts/ends
- source locator metadata
- **source text is not serialized into the pack**

The serialized reference artifact is `artifacts/m2cplus_reference_pack/`. Its size is only meaningful for the tiny fixture; the implementation stores suffix arrays as a differential/reference instrument and is intentionally less compact than the estate's bit-plane FM implementation.

Parity:

- candidate dictionaries: **21,018 / 21,018**
- novelty membership: **3,239 / 3,239**

Consequence on the tested domain: explicit long-term n-gram rows and a separate train-8 novelty table are redundant with the exact pack interface.

## Independent arithmetic oracle

The calibration additionally ran 10,000 random 80-bit operand pairs:

```text
greedy Zeckendorf == Ahlbach three-pass
```

Failures: **0**.

The larger 462,229-pair three-way estate result remains the external ledger of record; this release does not replace it.

## Free-run arbitration experiment

Six natural-text fixture prompts, 128 emitted lexical tokens each:

| policy | loops | median first repeat | mean states seen | training novel | prompt novel | state novel |
|---|---:|---:|---:|---:|---:|---:|
| frozen live-first | 6/6 | 33 | 42.5 | 23.4% | 27.0% | 33.2% |
| live+FM union v1 | 5/6 | 34 | 73.3 | 16.0% | 75.1% | 57.3% |
| orbit→hierarchy v2 | 5/6 | 34 | 86.2 | 18.1% | 76.6% | 67.3% |

This fixture is not held out from its small corpus pack, so these percentages are **mechanism diagnostics only** and must not be compared to the estate's held-out M-2 novelty numbers as model quality.

### Why v1/v2 respond differently

Frozen M-2 admits the live graph categorically first. In the motorcycle example the first repeated order-8 resolver state appears at step 27 and the walk closes on prompt-local/corpus-overlap transitions.

v1 removes that categorical priority. Exact corpus continuations participate in the same candidate union, so the motorcycle run follows the source continuation (`"so you think. Actually..."`) and does not repeat until step 104.

v2 detects the repeated resolver state and opens a previously unused hierarchy node. Across the six prompts this further increases mean distinct states from 73.3 to 86.2, but the hierarchy continuation can itself re-enter an exact corpus orbit. Thus **state-space opening is measured; coherence is not solved**.

## Typed/proof intervention

Question:

> What did Knox College host in the Lincoln-Douglas story, when did it honor Lincoln, and who directs its Lincoln Studies Center?

With domain 3 enabled:

> Knox College hosted the fifth Lincoln-Douglas debate, honored Abraham Lincoln in 1860, and houses the Lincoln Studies Center, directed by Rodney Davis, Douglas Wilson.

The first token (`Knox`) carries six typed evidence relations. The proof node is compact and parent-pointer ordered. Candidate schedule comparison selected `low_to_high`; the first token committed with 7 rules, 6 simulated cycles and 15 touched positions. All legal schedules reached the same canonical landing.

With domain 3 removed, the identical question begins with an unrelated root-pool continuation. The outputs are not byte-equal. This intervention establishes that the constructed answer is causally dependent on the reasoning domain rather than on the exact corpus/prompt resolver.

All eight typed controls emitted their complete expected answer exactly.

## Trace files

`results/m2cplus_trace.ndjson.gz` contains one row per emitted token for the calibration runs. Each row includes:

- run/prompt/policy identity
- four novelty coordinates
- orbit state and measured repeat period
- live candidate table
- FM exact interval, candidates, and source spans
- structural/typed proof evidence when active
- arbitration reason string
- all candidate schedule metrics
- selected schedule
- full physical R1/R3 events
- before/after canonical bit states and CRC

`results/m2cplus_calibration.json` is the compact aggregate plus selected proof/physical examples.

## Test gate

The repository passes **50 tests** as three bounded test commands because the combined historical suite exceeds this environment's single-call execution window:

- new M-2C+ gates: 6 passed
- algebra/memory/generation/tensor/parity: 16 passed
- system/QA/long-context/live tests: 28 passed

No failed assertion was hidden by the split.

## Unresolved theorem

The next decisive theorem is not “more FM.” Exact corpus retrieval is already an oracle-equivalent substrate on the tested domain. It is:

```text
Can a derived structural/reasoning domain continuously create useful new proof states
in unconstrained generation, without either collapsing into a finite live orbit or
merely replaying an exact corpus orbit?
```

That theorem should be tested only after the same three-domain machinery is compiled over the real DOCSEP FineWeb stream.
