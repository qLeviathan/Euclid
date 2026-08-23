# CASLO Complete Stateflow — all data and functions, with measured 64M example

This is the authoritative end-to-end map for the current runtime. It distinguishes language/provenance memory from the Fibbinary physical landing and connects the same candidate step to software, tensor controls, RTL, trace transport, replay, and visualization.

## Stateflow

```mermaid
flowchart TB
    A[Corpus document / future FineWeb row] -->|iter_documents / source reader| B[raw text]
    B --> C[ExactLexicalTokenizer.fit / encode / decode]
    B --> D[prepare_document]
    C --> E[PreparedDocument: token_ids + token_texts]
    D --> E
    E --> F[NaturalHierarchyMemory.observe_document]
    F --> G[DocumentNode]
    G --> H[ParagraphNode]
    H --> I[SentenceNode]
    F --> J[anchor_index: ordered lexical anchor → node IDs]
    E --> K[CompactNGramMemory.observe: local control]
    E --> L[NaturalHierarchicalCASLOModel.observe_document]
    L --> M[total_physical_value]
    L --> N[bounded live tail]
    M --> O[Zeckendorf encode]
    O --> P[canonical Fibbinary N]

    Q[user prompt] --> R[ExactLexicalTokenizer.encode]
    R --> S[NaturalHierarchyMemory.lookup_anchor]
    R --> T[CompactNGramMemory.retrieve]
    S --> U[hierarchy continuation candidate]
    T --> V[local continuation candidates]
    U --> W[candidate merge]
    V --> W
    P --> X[interact_candidate]
    W --> X
    X --> Y[compare_schedules: simultaneous / low→high / high→low]
    Y --> Z[CandidateInteraction records]
    Z --> AA[resolve: structural total order]
    AA --> AB[winner token + schedule]
    AB --> AC[NaturalHierarchicalCASLOModel._commit]
    AC --> AD[Canonicalizer.inject / inject_positions]
    AD --> AE[Canonicalizer._settle_parallel: SPLIT/CARRY frontier]
    AE --> AF[canonical N prime]
    AE --> AG[TraceEvent stream]
    AF --> AH[emitted exact token text]
    AH --> R

    P --> AI[Ahlbach three-pass arithmetic control]
    AB --> AI
    AI --> AJ[semantic parity assertion]
    AF --> AJ
    P --> AK[integer tensor realization]
    AK --> AJ

    AB --> AL[RTL candidate resolver]
    P --> AM[RTL canonicalizer]
    AL --> AM
    AM --> AN[trace tap → FIFO → CRC UART]
    AN --> AO[SerialDevice / protocol parser]
    AO --> AP[FPGA trace parity]

    AG --> AQ[generation ledger / audit]
    AQ --> AR[exact replay]
    AG --> AS[CASLO State Cascade]
    Z --> AS
    S --> AS
    AP --> AS
```

## Persistent and transient data objects

| Data object | Module / owner | Lifetime | Meaning |
|---|---|---|---|
| raw document text | corpus source | input | Exact source observation. |
| `ExactLexicalTokenizer.vocab` | `corpus/natural.py` | corpus/model | Deterministic token-piece↔ID relation. |
| `PreparedDocument` | `corpus/natural.py` | ingest | Exact token stream and automatically derived paragraph/sentence spans. |
| document/paragraph/sentence `NaturalNode` | `memory/natural_hierarchy.py` | language memory | Ordered source span, parent pointer, token interval, Zeckendorf node address. |
| `anchor_index` | hierarchy memory | language memory | Exact ordered anchor → source node IDs. |
| `CompactNGramMemory` | `memory/compact_ngram.py` | local-control memory | Short-context candidate/support control; not the distant source mechanism. |
| `tail` | `NaturalHierarchicalCASLOModel` | active | Bounded recent token state. |
| `total_physical_value` | model | active | Additive exact value used to reconstruct the current Fibbinary landing without storing millions of physical trace events during priming. |
| `fabric.state` / `N` | `caslo_live.Canonicalizer` | active physical state | Canonical 0/1 no-adjacent-1 Fibonacci occupancy. |
| recall cursor | natural model | active inference | Retrieved hierarchy node, its ordered token record and current continuation offset. |
| candidate tuple | inference | one generation step | token ID, support, structural depth, source. |
| `CandidateInteraction` | `generation/interact.py` | one generation step | Candidate's canonical result and schedule/cost comparison. |
| schedule result | `caslo_live.scheduler` | one candidate | Simultaneous / low→high / high→low path metrics with invariant final-state assertion. |
| `TraceEvent` | canonicalizer | physical proof | INJECT/SPLIT/CARRY/COMMIT event, position, cycle, frontier and state hash. |
| generation trace | model | replay/audit | Retrieval → candidates → winner → commit causal derivation. |
| CRC UART frame | live bridge | transport | FPGA trace record encoded for resynchronizing host capture. |
| State Cascade data | renderer/UI | proof surface | Synchronized semantic candidate and physical event trajectory. |

## Authoritative function chain

| # | Function | Input → output | Responsibility |
|---:|---|---|---|
| 1 | `ExactLexicalTokenizer.fit` | texts → vocabulary | Deterministic lexical identity. |
| 2 | `ExactLexicalTokenizer.encode/decode` | text ↔ token IDs | Exact reversible boundary. |
| 3 | `prepare_document` | text + tokenizer → `PreparedDocument` | Automatic document/paragraph/sentence span construction. |
| 4 | `NaturalHierarchyMemory.observe_document` | prepared document → hierarchy nodes/index | Long-context provenance memory. |
| 5 | `CompactNGramMemory.observe` | token sequence → short-context counts | Local comparison baseline. |
| 6 | `NaturalHierarchicalCASLOModel.observe_document` | prepared document → model state | Streams context; updates hierarchy, tail and aggregate physical value. |
| 7 | `append_prompt` | prompt → query IDs + loaded canonical `N` | Adds query and materializes active physical landing. |
| 8 | `NaturalHierarchyMemory.lookup_anchor` | ordered prompt anchor → source node/path | Distant exact-span retrieval. |
| 9 | `CompactNGramMemory.retrieve` | live tail → local candidates | Local continuation control. |
| 10 | `activate_recall` | lookup → recall cursor | Creates hierarchical continuation state. |
| 11 | `generate_step` | active model → candidate set | Merges hierarchy and local futures. |
| 12 | `interact_candidate` | `N` + token → physical alternatives | Simulates candidate perturbation. |
| 13 | `compare_schedules` | candidate positions → 3 legal schedules | Separates semantic destination from physical realization cost. |
| 14 | `resolve` | interactions → deterministic winner | Structural depth → support → physical work → token ID ordering. |
| 15 | `_commit` | winner + schedule → `N'` + trace | Evidence-grade physical state transition. |
| 16 | `Canonicalizer.inject[_positions]` | delta positions → transient state | Injects Fibbinary perturbation. |
| 17 | `Canonicalizer._settle_parallel` | transient → canonical | Parallel SPLIT/CARRY frontier to settlement. |
| 18 | recursive `generate` | repeated `generate_step` → token stream | Autoregressive continuation. |
| 19 | replay/audit | trace → reconstructed result | Exact evidence identity. |
| 20 | `render_natural_cascade.py` | result JSON → SVG/HTML | Measured State Cascade proof surface. |
| 21 | Ahlbach three-pass control | canonical operands → canonical sum | Independent finite-window arithmetic parity path. |
| 22 | integer tensor ops | batches → reference-equivalent integer states | Parallel software realization. |
| 23 | RTL resolver/canonicalizer | same semantic inputs → hardware state | FPGA realization target. |
| 24 | trace tap/FIFO/CRC/UART | RTL events → frames | Physical evidence transport. |
| 25 | `SerialDevice`/parser | frames → host events | Live FPGA ingestion and parity. |

## Measured 64M example

```text
SOURCE — token 0
Alice paragraph
paragraph node 2 · Zeck 100
    ↓ parent
Document node 1 · Zeck 10
    │
    │ 64,009,978 intervening lexical context tokens
    ▼
QUERY
Alice was beginning to get very tired of sitting by her sister on the bank, 
    │
    ├─ lookup_anchor → paragraph node 2 → document node 1
    │                  source distance at first generation = 64,010,009
    │
    ├─ local.retrieve → "and", "not", "`" local controls
    │
    ▼
CANDIDATE INTERACTIONS
"and"  hierarchy depth 31  activity 22  cycles 4  rules 4  touched 8  ← WINNER
"not"  local     depth 2   activity 29  cycles 2  rules 5  touched 13
"`"    local     depth 2   activity 44  cycles 8  rules 8  touched 15
    │
    ▼
resolve → "and"
    │
    ▼
Zeck token address 101000 → physical P35 + P37
    │
    ├─ simultaneous activity 25 / cycles 5
    ├─ LOW→HIGH    activity 22 / cycles 4  ← selected
    └─ HIGH→LOW    activity 25 / cycles 5
         ALL THREE LAND ON THE SAME CANONICAL N'
    │
    ▼
COMMIT + TraceEvents
    │
    ▼
recursive continuation (80 lexical tokens, exact)
and of having nothing to do: once or twice she had peeped into the book her sister was reading, but it had no pictures or conversations in it, and what is the use of a book, thought Alice,
    │
    ▼
exact physical replay = True
```

## Reading the system correctly

The 2048-position Fibbinary fabric is **not** a literal 64M-token storage register. Ordered language/provenance lives in hierarchical memory and source/trace storage. `N` is the current canonical physical landing. A retrieved candidate becomes a delta against `N`; the scheduler chooses among legal realization paths; the canonical landing is invariant under the tested schedules; trace records how the landing was reached.

See the rendered diagrams:

- `docs/CASLO_COMPLETE_STATEFLOW_VERTICAL.svg` — all layers and functions.
- `docs/CASLO_STATE_CASCADE_64M.svg` — the measured first-token candidate cascades.
- `artifacts/CASLO_NATURAL_64M_DEMO.html` — interactive candidate/cascade viewer.
