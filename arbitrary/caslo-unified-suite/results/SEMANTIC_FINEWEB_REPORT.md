# CASLO Structural-Semantic FineWeb Long-Context Report

## Result

The exact lexical-anchor dependency has been removed for this experiment. Four real `HuggingFaceFW/fineweb` Dataset Viewer examples were inserted once into CASLO hierarchy memory and excluded from the local n-gram control. Each was queried with an unseen paraphrase. Exact-anchor lookup failed for all four queries; structural-semantic retrieval returned the intended FineWeb template at top-1 for all four.

The main source paragraph began at token 0. After **64,003,135 lexical context tokens**, the paraphrase query retrieved that paragraph and CASLO generated the full **72-token** remainder exactly. Independent physical replay matched the final Fibbinary state.

> Generated excerpt: `Or so you think. Actually …`

## Retrieval law

`StructuralSemanticIndex` is deterministic and integer-only. It does not use embeddings, logits, cosine similarity, or an external model. Candidate discovery is by inverted indices over deduplicated sentence/paragraph structures. Its evidence consists of normalized content terms, named spans, numeric tokens, adjacent content pairs, and relative term order.

For the main query, exact-anchor lookup was false. Structural retrieval matched six rare content terms, five adjacent relations and eleven order agreements, yielding semantic depth **16**. The source was at token **0**.

## Scale ladder

| Context | Provenance nodes | Unique semantic records | Prime rate | Semantic-index build | Generation | Peak RSS | Exact continuation | Physical replay |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1,003,954 | 69,511 | 2,424 | 5.71M tok/s | 0.148s | 30.73 tok/s | n/a | True | True |
| 8,002,609 | 553,007 | 2,424 | 4.11M tok/s | 0.241s | 31.99 tok/s | 439.3 MiB | True | True |
| 64,003,135 | 4,421,292 | 2,424 | 3.36M tok/s | 3.621s | 30.85 tok/s | 2548.3 MiB | True | True |

The semantic search surface stayed at **2,424 unique sentence/paragraph records** because repeated context instances share template structure; provenance still records every observed instance. This is the intended separation between historical evidence and active retrieval structure.

## Four paraphrase controls

| FineWeb example | Exact anchor | Top-1 correct | Score | Semantic depth | Matched structure |
|---|---:|---:|---:|---:|---|
| `fineweb-motorcycle` | False | True | 6285 | 16 | terms: brand, man, motorcycle, new, spin, take; entities: — |
| `fineweb-49ers` | False | True | 7443 | 24 | terms: 49er, cornerback, knee, left, ligament, shawntae, spencer; entities: shawntae spencer |
| `fineweb-insurance` | False | True | 4251 | 9 | terms: alive, george, johannesen, letter; entities: george johannesen |
| `fineweb-clara` | False | True | 5334 | 16 | terms: cancer, clara, old, woodward, year; entities: clara woodward |

## First generated token: semantic choice and physical realization

The hierarchy proposed `Or` at structural depth **16**. The selected physical schedule was **high_to_low**, with activity proxy **13**, **2** cycles, **2** rewrites and **5** touched Fibonacci positions. All legal schedules produced the same canonical state.

Local control candidates at the same state:

- `'\n\n'` — depth 1, activity 22, cycles 3, touched 9, schedule `high_to_low`.
- `'\n\n\n'` — depth 1, activity 42, cycles 5, touched 18, schedule `simultaneous`.
- `'”'` — depth 1, activity 16, cycles 2, touched 7, schedule `simultaneous`.

## What this proves

- Exact ordered lexical-prefix lookup is not necessary for the demonstrated distant retrieval.
- A never-seen paraphrase can select a distant CASLO sentence/paragraph structure using inspectable integer evidence.
- The selected continuation still enters the unchanged candidate-interaction → schedule comparison → deterministic resolver → canonical commit → replay path.
- Long-range provenance and active semantic search are separate data structures.

## What this does not prove

- This is **not** a representative FineWeb shard benchmark. Only four real Dataset Viewer examples were available in this runtime.
- The 64M intervening context is repeated CASLO technical prose, so the 2,424-record semantic surface is much smaller and less diverse than a real 64M-token web corpus.
- The retrieval law is structural/lexical and inspectable; it is not yet a learned general semantic representation.
- Activity proxy is not joules, and RTL/physical FPGA parity still requires the board/toolchain.

## Next unresolved proposition

Ingest a representative FineWeb shard, derive/promote relations without hand-selected query targets, hold out documents/continuations, and measure retrieval recall, continuation accuracy, candidate-set growth, collision classes, active memory touched, and physical candidate work as corpus/context scale increases.

## Reproduce

```bash
export PYTHONPATH=src:.
pytest -q
python -m caslo_lm.cli semantic-demo --target-tokens 1000000 --max-new 72 --out results/semantic_fineweb_long_context.json
```
