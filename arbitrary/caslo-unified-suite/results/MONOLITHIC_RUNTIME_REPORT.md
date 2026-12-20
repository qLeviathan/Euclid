# CASLO Monolithic Runtime + Multi-Step Reasoning Report

## Result

The M-2C+ three-domain runtime now has one controlling entrypoint (`caslo.py`) for corpus ingestion, tokenizer selection, context policy, model compilation/checkpointing, typed/recursive reasoning, generation, serving, latency benchmarking, and FPGA workset planning. FineWeb remains the default fixture, but the corpus adapter is generic and can mix manifests, JSON/JSONL, text directories, inline records, and optional Hugging Face streaming sources.

## Sealed model

- records: **84** across **10** shards
- lexical tokens: **3584**
- vocabulary: **1169**
- typed relations: **484**
- predicates: **49**
- model source text embedded: **no**
- compiled pack includes saved BWT and flattened rank postings for mmap startup.

## Multi-step math theorem

All **8/8** evidence-grounded programs reached identical final canonical outputs under the explanatory `unit` difference walk and the efficient `zeck_chunk` difference walk.

| program | answer | chunk transitions | unit transitions | chunk cycles | unit cycles |
|---|---|---:|---:|---:|---:|
| ticket_bundle_coupon_four_cases | The two Rollins admissions sum to $12; the $15 coupon is $3 larger, and across four equal cases that gap totals $12. | 8 | 10 | 8 | 12 |
| percentage_gap_of_gaps | The school-location gap is 18 percentage points and the second numeric gap is 70; the difference between those gaps is 52 percentage points. | 8 | 140 | 13 | 272 |
| miracle_pneumonia_pairings | There are 3 unique corroborated dates and 3 unique scoring systems, giving 9 date-system pairings. | 3 | 3 | 2 | 2 |
| polymer_experiment_date_slots | The kit has 20 experiments and there are 3 corroborated dates, so the Cartesian experiment-date schedule has 60 slots. | 9 | 9 | 12 | 12 |
| summit_experiment_gap_doubled | The count gap is 27; twice that gap is 54. | 9 | 33 | 9 | 55 |
| pedrosa_race_count_scaled | The reported counts sum to 9 races; tripling that arithmetic control gives 27. | 8 | 8 | 6 | 6 |
| currency_nested_control | The coupon-admission difference is $8; adding it to the $20,000 steer sale gives $20008. | 2 | 9 | 4 | 18 |
| deep_cross_evidence_control | The school gap is 18; tripled it is 54. The second gap is 70, leaving a final difference of 16 percentage points. | 13 | 110 | 19 | 207 |

The two largest savings in this fixture are **140 -> 8** and **110 -> 13** state transitions. This is not an energy claim; it is a reduction in explicit recursive state-transition work while preserving the canonical semantic result.

## Low-latency persistence

Current tiny-fixture measurement: sealed bundle metadata-prewarm load **8.48 ms**. Twenty warm typed-proof requests had mean **1.746 ms**, min **1.574 ms**, max **2.735 ms**. Fast math-plan requests in the same run ranged from **1.253 to 5.636 ms**. These are mechanism-fixture timings, not FineWeb-scale forecasts.

The serving rule is more important than the small number: **compile once, mmap once, keep the process resident, and never rebuild FM/relation structures on the request path.** Evidence-grade answer-token physicalization is separable from time-to-first-answer planning.

## FPGA infrastructure decision

The full corpus/hierarchy/relation/provenance pack stays on host NVMe/RAM. The FPGA is a hot transition engine receiving only `(N, bounded candidates, support/depth, delta masks)` and returning `(winner, selected schedule, N', CRC, work metrics)`. This keeps transport and BRAM proportional to active inference work rather than corpus size. `src/caslo_lm/runtime/fpga_transport.py` defines the first bounded W<=64 work packet.

## Tests

Bounded gates after integration: **55 tests passed, 0 failures** (23 system/M-2C+/QA/monolith; 16 algebra/memory/generation/tensor/parity; 16 long-context/live/protocol/runtime/replay).

## Open propositions

1. Compile the same sealed format over the estate DOCSEP/FineWeb tape rather than the 84-record mechanism fixture.
2. Persist hierarchy H in the same no-rebuild manner as F and R; the current bundle can reload exact corpus and typed relations without source text, while free-generation hierarchy traversal still needs source records mounted.
3. Replace source-pattern-specific semantic extraction with a derived/open-domain typed relation compiler.
4. Run multi-step reasoning depth/fanout ladders and compare `unit`, `zeck_chunk`, tensor, RTL, ECP5, and iCE40 semantic landing parity.
5. Measure end-to-end token latency as host retrieval + wire + FPGA settle, then board joules/token only after synchronized power capture.
