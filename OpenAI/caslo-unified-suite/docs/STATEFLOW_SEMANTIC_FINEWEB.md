# CASLO structural-semantic stateflow

This document is the authoritative data/function map for the non-exact FineWeb retrieval experiment. It distinguishes observation memory, active retrieval structure, candidate inference, physical realization, evidence trace, and the hardware parity path.

## Measured example carried through this stateflow

- Source surface: four real `HuggingFaceFW/fineweb` Dataset Viewer examples plus CASLO technical prose as intervening context.
- Main source record: `fineweb-motorcycle`, observed once at source token 0 and excluded from `CompactNGramMemory`.
- Query: an unseen paraphrase; `NaturalHierarchyMemory.lookup_anchor(...)` returns no exact anchor.
- Context before query: **64,003,135 lexical tokens**.
- Structural semantic lookup: top-1 correct, integer score **6285**, semantic depth **16**, 83 candidate structures considered.
- Matching evidence: `brand`, `man`, `motorcycle`, `new`, `spin`, `take`; 5 adjacent content relations and 11 pairwise order agreements.
- Generated continuation: **72/72 lexical tokens exactly match the remainder of the retrieved source paragraph**.
- Independent physical replay: exact.
- Provenance hierarchy: **4,421,292 nodes**.
- Deduplicated semantic retrieval surface: **2,424 unique sentence/paragraph records**.
- First generated token: `Or`.
- Winning physical schedule: **high_to_low**; activity proxy 13, 2 cycles, 2 rewrite rules, 5 touched positions.
- The three schedule realizations of the winning token settle to the same canonical state.

The experiment demonstrates non-exact deterministic structural retrieval and long-range causal generation. It does not establish representative held-out FineWeb language quality or physical energy savings.

---

## 1. Observation and deterministic lexical coordinates

### Persistent input data

`data/fineweb_viewer_sample.json`
: Small attributed fixture containing the four real FineWeb Dataset Viewer source examples used in this proof.

Intervening CASLO prose
: Repeated project/research documents used to create long context while preserving reproducibility.

### Functions and data

`ExactLexicalTokenizer.fit(texts)`
: Establishes the deterministic lexical vocabulary used by the experiment.

`ExactLexicalTokenizer.encode(text) -> tuple[token_id, ...]`
: Converts text to an exact ordered lexical token sequence.

`ExactLexicalTokenizer.decode(ids) -> text`
: Exact reconstruction boundary used in round-trip tests and generation rendering.

`prepare_document(template_id, title, text, tokenizer) -> PreparedDocument`
: Creates immutable document structure containing token IDs and character/token spans for document, paragraph, and sentence hierarchy.

`PreparedDocument`
: Template-level immutable linguistic observation. Important fields are template identity, title, full token sequence, paragraph structures, sentence structures, and token count.

State transition:

```text
raw text
  -> tokenizer.fit/encode
  -> exact ordered lexical token IDs
  -> prepare_document
  -> PreparedDocument
```

---

## 2. Historical provenance hierarchy

### Data

`NaturalHierarchyMemory.nodes: dict[int, NaturalNode]`
: Every observed document/paragraph/sentence instance receives provenance coordinates. Repeated template text can therefore have many historical nodes without duplicating the retrieval template.

`NaturalNode`
: Carries node ID, kind, template ID, source token interval, relative interval, parent/child relationships, and content boundaries.

`NaturalHierarchyMemory.templates`
: Canonical prepared document templates from which node text/tokens can be reconstructed.

### Functions

`NaturalHierarchyMemory.observe_document(doc)`
: Appends document/paragraph/sentence provenance nodes and advances total observed token position.

`NaturalHierarchyMemory.record_text(node_id)`
: Reconstructs the textual structure represented by a node.

`NaturalHierarchyMemory.record_tokens(node_id)`
: Returns its exact token sequence.

`NaturalHierarchyMemory.lookup_anchor(tokens)`
: Exact-anchor control. In the semantic experiment this is explicitly tested and must fail for the paraphrase queries.

State transition:

```text
PreparedDocument
  -> observe_document
  -> document provenance node
      -> paragraph provenance nodes
          -> sentence provenance nodes
```

Historical provenance may grow with observations. It is not the same object as the active semantic search surface.

---

## 3. Deduplicated structural-semantic retrieval surface

### Data

`StructuralSemanticIndex.records: list[SemanticRecord]`
: One record per unique sentence/paragraph template structure admitted to active search.

`SemanticRecord`
: Stores record/node identity and deterministic features: normalized content terms, named spans, numbers, adjacent content-term relations, and ordered term sequence.

`StructuralSemanticIndex.term_index`
: Inverted index from normalized content term to candidate record IDs.

`StructuralSemanticIndex.entity_index`
: Inverted index from normalized named span to candidate record IDs.

`StructuralSemanticIndex.df`
: Document frequency counts used to compute integer rarity evidence.

### Functions

`StructuralSemanticIndex.build()`
: Deduplicates hierarchy nodes by template/kind/relative span, derives inspectable structural features, and constructs inverted indices.

`StructuralSemanticIndex.retrieve(query_text) -> (SemanticLookup, ranked_rows)`
: Derives the same features from an unseen query, discovers candidates through inverted indices, computes integer evidence, and returns the deterministic highest-ranked structure.

The score is integer-only. It combines:

```text
16 * rarity evidence
+ 96 * matched named spans
+ 24 * matched numeric relations
+ 12 * adjacent content relations
+ 3  * relative-order agreements
+ 8  * matched content terms
```

`semantic_depth`
: An interpretable structural depth derived from the amount and organization of matching evidence. It replaces exact-prefix depth for semantic recall; it is not a probability.

`SemanticLookup`
: Causal retrieval object carrying node ID, source position/distance, hierarchy path, candidate count, score, semantic depth, matched terms/entities/bigrams, order agreement, and query text.

`StructuralSemanticIndex.continuation_after_match(lookup)`
: Returns the source continuation after the matched sentence/structure. Crucially, the paraphrase is not converted back into an exact source prefix.

Measured 64M state:

```text
4,421,292 provenance nodes
        |
        | build/deduplicate
        v
2,424 active sentence/paragraph SemanticRecords
        |
        | unseen paraphrase
        v
83 candidate structures
        |
        | integer structural resolution
        v
fineweb-motorcycle source structure @ token 0
```

---

## 4. Local control memory

### Data

`CompactNGramMemory`
: Bounded local exact-context control memory. The four FineWeb source examples are deliberately not inserted here.

### Function

`CompactNGramMemory.retrieve(tail, top_k)`
: Returns local candidate tokens and support from the bounded live tail.

This creates the control comparison:

```text
long-range structural candidate
vs.
local n-gram candidates
```

without giving the local model access to the distant FineWeb source.

---

## 5. Streaming model state

### Object

`NaturalHierarchicalCASLOModel`

Persistent active fields:

`tail`
: Bounded recent lexical context.

`fabric: Canonicalizer`
: Current canonical Fibbinary physical landing.

`total_physical_value`
: Exact additive physical value used for bulk context construction and independent state checking.

`context_tokens`
: Absolute lexical stream position.

`recall: RecallCursor | None`
: Active distant continuation cursor after exact or structural-semantic retrieval.

`trace`
: Generation-step evidence records.

### Functions

`observe_document(doc)`
: Updates provenance hierarchy, additive physical landing value, total context count, and bounded live tail.

`append_prompt(text)`
: Adds query/prompt tokens to the physical landing and live tail.

`finalize_context()`
: Materializes the bulk additive physical value as the canonical Fibbinary state before evidence-grade generation.

`activate_semantic_recall(query_text, index)`
: Runs structural retrieval and installs a `RecallCursor` whose sequence is the source continuation, whose `base_depth` is semantic depth, and whose `semantic_support` is the bounded integer retrieval evidence.

`RecallCursor`
: Contains the `SemanticLookup`, source continuation token sequence, current offset, base structural depth, and semantic support.

---

## 6. Candidate construction and deterministic resolution

For every generated step:

`NaturalHierarchicalCASLOModel.generate_step()`

performs:

1. `CompactNGramMemory.retrieve(...)` for local controls.
2. Reads the next token from `RecallCursor`, if active.
3. Merges candidates by token ID while preserving source (`local` or `hierarchy`).
4. Calls `interact_candidate(...)` for every candidate.
5. Calls `resolve(...)` on the resulting `CandidateInteraction` records.
6. Commits the winner with its selected physical schedule.
7. Advances or clears the recall cursor.
8. Appends an evidence record.

### `CandidateInteraction`

For candidate token `c` in state `N`:

```text
N
 + Zeckendorf token delta D(c)
 -> simulate legal schedules
 -> canonical N'_c
 -> physical work metrics
 + structural support/depth
 -> CandidateInteraction
```

Fields include token ID, integer support, context/semantic depth, token address, selected schedule, activity proxy, cycles, rewrites, touched positions, resulting state, and all schedule alternatives.

### `interact_candidate(current_state, token_id, support, context_depth, ...)`

Uses `compare_schedules(...)` to evaluate:

- simultaneous
- low_to_high
- high_to_low

All admitted schedules must settle to one identical canonical result.

### `resolve(interactions)`

Deterministic total ordering. Structural depth/support distinguishes linguistic evidence; physical work acts only according to the defined resolver ordering. No floating probability is introduced.

Measured first-token candidate set at 64M:

```text
'Or'       hierarchy depth 16 support 6285 -> high_to_low -> activity 13, cycles 2, touched 5 -> WINNER
'”'        local     depth  1             -> simultaneous -> activity 16, cycles 2, touched 7
'\n\n'      local     depth  1             -> high_to_low  -> activity 22, cycles 3, touched 9
'\n\n\n'  local     depth  1             -> simultaneous -> activity 42, cycles 5, touched 18
```

---

## 7. Physical Fibbinary realization

### Data

`N`
: Current canonical Fibbinary state.

`D(c)`
: Incoming token perturbation represented by its Zeckendorf-active Fibonacci positions.

`TraceEvent`
: Evidence event emitted by injection/canonicalization. Includes event/cycle/position/rule and auxiliary propagation coordinates.

### Functions

`Canonicalizer.load(state)`
: Installs a canonical state.

`Canonicalizer.inject(position, magnitude)` / `inject_positions(positions)`
: Applies perturbation and executes local bidirectional Fibonacci normalization.

Local rule families:

- boundary and general multiplicity split
- adjacent Fibonacci carry/fusion
- active-frontier propagation
- canonical commit

`NaturalHierarchicalCASLOModel._run_schedule_trace(...)`
: Executes one selected schedule in an isolated canonicalizer and captures the exact physical cascade for visualization.

`NaturalHierarchicalCASLOModel._commit(...)`
: Executes the winning schedule on the authoritative live fabric, updates physical value/context/tail, and records before/after state, checksum, physical metrics, and events.

`state_hash32(state)`
: Lightweight state identity used by the live trace protocol. Audit evidence also has stronger chained integrity in the live suite.

---

## 8. Exact replay and evidence

Generation records preserve:

```text
query/retrieval evidence
candidate set
all candidate structural evidence
all legal schedule measurements
winner
before state
physical events
committed state
state checksum
emitted token
```

Independent additive/state replay is required to reproduce the final Fibbinary landing exactly. In the 64M semantic run it did.

The State Cascade renderer consumes measured `cascade_candidates`; it does not invent propagation geometry on the host.

Artifacts:

- `docs/CASLO_SEMANTIC_CASCADE_64M.svg`
- `docs/CASLO_SEMANTIC_CASCADE_64M.png`
- `artifacts/CASLO_SEMANTIC_64M_DEMO.html`

---

## 9. Reference/tensor/paper/RTL/FPGA parity branch

The semantic decision produces one token and one token perturbation. From that point, physical realization has shared golden semantics:

```text
                         chosen candidate D
                                 |
           +---------------------+--------------------+
           |                     |                    |
           v                     v                    v
CASLO sparse frontier     Ahlbach three-pass     integer tensor
reference canonicalizer      reference              realization
           |                     |                    |
           +---------------------+--------------------+
                                 |
                         REQUIRE SAME N'
                                 |
                                 v
                           semantic RTL
                                 |
                          canonicalizer RTL
                                 |
                           trace tap / FIFO
                                 |
                             CRC framing
                                 |
                               UART
                                 |
                            physical FPGA
                                 |
                         captured TraceEvents
                                 |
                        FPGA state == N' ?
```

The Ahlbach three-pass implementation is an independent literature-grounded arithmetic control. The live UART/FPGA bridge remains the point where simulation is replaced by the physical device without changing the language-model state law.

---

## 10. Complete measured example

```text
FineWeb observation at token 0
  "motorcycle" sentence/paragraph
        |
        | observe_document
        v
NaturalHierarchyMemory provenance
        |
        | 64,003,135 lexical tokens later
        v
UNSEEN PARAPHRASE QUERY
  "A man was about to take his brand new motorcycle for a spin,
   but the setup was misleading. What happened next?"
        |
        +--> exact lookup ----------------------------> FALSE
        |
        +--> StructuralSemanticIndex.retrieve
                matched content/order relations
                score 6285
                semantic depth 16
                top-1 = source record @ token 0
                        |
                        v
              continuation_after_match
                        |
                        v
                  RecallCursor
                        |
          +-------------+-------------+
          |                           |
          v                           v
  hierarchy next token           local control
          'Or'               punctuation/newlines
          |                           |
          +-------------+-------------+
                        |
                        v
                interact_candidate
                        |
                 three schedules
                        |
                        v
                      resolve
                        |
                        v
          WINNER = 'Or', high_to_low
            activity 13 / cycles 2
            rules 2 / touched 5
                        |
                        v
                    _commit
                        |
                        v
                  canonical N'
                        |
             +----------+----------+
             |                     |
             v                     v
          emit 'Or'             TraceEvents
             |                     |
             +----------+----------+
                        |
                    repeat x72
                        |
                        v
          source continuation 72/72 exact
                        |
                        v
             independent physical replay exact
```

---

## 11. What is proved and what remains

### Executably supported by this run

- An unseen paraphrase can retrieve the intended distant FineWeb-derived source structure without an exact anchor.
- Four independent paraphrase controls returned their intended source template at top-1.
- Exact-anchor lookup failed on all four controls.
- The distant source can alter deterministic generation after ~64M lexical tokens.
- The complete source remainder tested here generated exactly.
- Physical candidate schedules remain semantically confluent while exposing different logical work.
- The committed physical state replays exactly.

### Not established

- Representative held-out FineWeb next-token quality.
- Learned general semantic equivalence or paraphrase understanding beyond the explicit structural feature law.
- Scaling behavior when the semantic surface itself contains millions/billions of diverse unique web structures rather than 2,424 deduplicated records.
- Physical energy advantage in joules.
- Final physical FPGA parity for this semantic generation path.

The next large theorem is therefore **diverse FineWeb shard scaling**: build the same structural retrieval law over a large, non-repeated FineWeb sample, hold documents out of local memory, evaluate paraphrase/distant dependency/next-token behavior, and measure how active retrieval candidates, memory traffic, and physical work scale as semantic diversity grows.
