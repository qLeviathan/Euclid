# CASLO current-environment proof harness - results

Date: 2026-08-23

## Verdict

The current prototype validates the Zeckendorf/CASLO arithmetic substrate, deterministic replay, schedule/state separation, hierarchical long-range associative memory, streaming memory construction, and an integer tensor realization. It does **not** yet establish a general language-resolution law or a FineWeb-trained long-context language model.

The most important counterexample is semantic ambiguity. In the toy corpus, `the cat -> {sat, ate}` has equal structural language evidence. A representation-dependent arithmetic-cost preference would create an arbitrary answer, so the hardened resolver now preserves the tie and marks the emitted token as a deterministic tie-break. A new contextual relation is required to resolve such cases linguistically.

## Executed propositions

### Arithmetic

- Ahlbach/Frougny/Pippenger local rule identities: 2,054 value-preservation checks, 0 failures.
- Local recurrence canonicalizer: 16,384 exhaustive integer-addition pairs, 0 failures.
- Random width-2048 canonical additions: 250 cases, 0 value/canonicality failures.
- Random rewrite-order confluence: 2,000 cases, 0 failures, 0 nontermination; maximum 25 local rewrites in this test.

The local canonicalizer is a recurrence-derived rewrite engine. It is not claimed to be the paper's exact optimized three-pass finite automaton.

### Schedule versus semantic state

1,000 randomized F2-injection experiments compared one batch injection, sequential D=1 injections, and random partitions of the same total D.

- semantic final-state failures: 0
- physical event-path differences: 982 / 1,000
- mean rewrite events: batch 148.069; sequential 64.425; random partition 104.925
- mean occupancy toggles: batch 145.906; sequential 168.224; random partition 158.406
- sequential had fewer rewrite events than batch in 98.2% of cases

Important: rewrite-event count and occupancy-toggle count rank schedules differently. Therefore neither quantity alone is a sufficient FPGA energy objective.

### Ordered state

Exact bounded order rail test:

- 7,776 length-5 sequences over a 6-symbol alphabet
- collisions: 0

This proves only the tested positional order construction, not that the current representation is the final FPGA-optimal order representation.

### Streaming memory construction

A 4,000-token corpus was ingested with chunk sizes 1, 3, 7, 31, 128, 511, and 1,024.

Every chunking produced exactly the same memory table as monolithic ingestion.

This establishes the streaming construction needed before large corpus shards are introduced.

### Deterministic replay

- 200 generation states replayed
- JSON-normalized generation trace equality: exact
- failures: 0

### Tensor realization

PyTorch 2.10 CPU only; CUDA is unavailable in this environment.

Batch 2,048, width 96:

- reference median: 0.3063 s
- tensor median: 0.06473 s
- observed CPU speedup: 4.73x
- parity mismatches: 0

Batch 64, width 2,048:

- reference: 1.9357 s
- tensor: 0.21188 s
- observed CPU speedup: 9.14x
- parity mismatches: 0

Packed canonical state test, 1,024 x 2,048 states:

- round-trip mismatched bits: 0
- int64-per-digit representation: 16,777,216 bytes
- packed representation: 262,144 bytes
- representation reduction: 64x
- XOR/AND two-bitplane reconstruction of raw {0,1,2} digit sums: 0 mismatches

These results prove parity and useful vectorization on this CPU. They are not GPU measurements.

### Long-context episodic hierarchy

A relation `alpha -> red` was inserted at the beginning of the context. The final token was `alpha`. No full-history scan was used at query time.

| Context tokens | Prediction | Hierarchy blocks / touches |
|---:|---|---:|
| 32 | red | 5 |
| 128 | red | 7 |
| 512 | red | 9 |
| 2,048 | red | 11 |
| 8,192 | red | 13 |
| 32,768 | red | 15 |

All six tests passed. The number of touched aggregate blocks grew logarithmically in this construction.

A second 2,053-token test stored `alpha -> red` and later `alpha -> blue`. Adding the cycle coordinate to the merged relation allowed the final `alpha` query to return the latest binding, `blue`, with two hierarchy-block touches.

This is evidence for long-range associative memory. It is not, by itself, evidence for general natural-language long-context reasoning.

## Generation results

### Toy corpus

Corpus:

- the cat sat on the mat
- the dog sat on the rug
- the cat ate the fish
- the dog ate the food

`the cat sat on the` resolved uniquely to `mat` from multi-scale structural memory.

`the cat` produced equal structural evidence for `sat` and `ate`. The hardened model reports a structural equivalence class of size 2 and then uses only an explicit deterministic token-ID tie-break for emission.

Vocabulary-relabel test:

- 64 random token-ID permutations
- structural tie preserved: 64 / 64
- deterministic emitted tie-break: `ate` 34 times, `sat` 30 times

This is the correct failure signal: the current state/memory law has not supplied enough linguistic information to resolve that ambiguity. Token numbering must not be mistaken for semantic evidence.

### Natural-language proxy corpus

FineWeb shards are not mounted in this sandbox. The uploaded Zeckendorf paper was therefore used only as a real-text proxy corpus.

- total tokens: 5,571
- training tokens: 4,456
- held-out tokens: 1,115
- evaluated held-out positions: 1,099
- true-next-token present in candidate set: 21.11%
- exact next-token accuracy: 10.10%
- no-candidate rate: 32.67%

Generation from contexts observed in the training section reproduced 32-token continuations. Generation from the held-out boundary stopped immediately with `no_candidates`.

Therefore the current static generator is best described as a deterministic multi-scale structural continuation memory. It is not yet a generalized language model.

## FPGA / RTL status

506 recurrence identities underlying the RTL-shaped rewrite rules were checked with zero failures.

A reference SystemVerilog rewrite engine was generated at:

`rtl/caslo_rewrite_engine.sv`

The current environment does not contain `iverilog`, `verilator`, or `yosys`. Consequently:

- RTL compile: not executed
- RTL simulation parity: not executed
- synthesis: not executed
- LUT/FF count: not measured
- physical FPGA power/toggle measurements: not measured

The hardware theorem remains open until a simulator/synthesizer is available.

## FineWeb status

The repository inventory refers to FineWeb-related assets, but no FineWeb shard or actual repository tree is mounted in the current sandbox. FineWeb corpus-scale results therefore remain unexecuted.

The streaming memory construction has been tested independently of chunk size, so the next real FineWeb experiment can use the same semantic construction.

## What the tests changed in the architecture

1. **Physical normalization activity is a metric, not yet a language preference.** Using rewrite count to decide between equally supported words introduces representation-dependent behavior.
2. **Cycle/order must survive hierarchical aggregation.** A pure count aggregate cannot distinguish an earlier binding from a later replacement.
3. **Semantic state and physical schedule are separate.** Final canonical state stayed invariant while event and toggle costs changed substantially.
4. **Tensorization is a valid realization of the same arithmetic.** The tested integer tensor canonicalizer is bit-exact with the reference implementation.
5. **Long context is already plausible as hierarchical relation memory.** The missing proposition is not storage distance; it is sufficiently expressive contextual resolution.

## Next theorem to attack

The next proposition is:

> Given several corpus-supported continuations with equal local support, what additional CASLO state relation distinguishes the continuation using wider sentence/paragraph/document context in a token-label-invariant way?

That should be solved before treating arithmetic activity, token address magnitude, or deterministic ID order as semantic evidence.

## Reproduce

```bash
python caslo_harness.py --pdf-text paper.txt --outdir results
```

The full run used for the principal result table completed in about 15 seconds in this sandbox.
