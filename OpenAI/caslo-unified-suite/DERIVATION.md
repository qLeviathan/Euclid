# CASLO derivation

This file records the construction as definitions, necessities, executable propositions, counterexamples, and consequences.

## 1. Canonical Fibonacci state

**Definition.** A physical CASLO digit vector uses weights `F2=1, F3=2, ...`. A canonical state contains only 0/1 digits and no adjacent 1s.

**Necessity.** The same integer must not possess multiple settled physical forms.

**Construction.** `encode_value` is the mathematical greedy oracle. `caslo_live.Canonicalizer` is the local split/carry relaxation realization.

**Proposition.** Canonicalization preserves value, is idempotent, and agrees with the oracle.

**Demonstration.** `tests/algebra/test_lm_algebra.py` and the earlier frontier randomized suites.

**Counterexample.** Locality is not worst-case bounded. Alternating adversarial occupancy can propagate across almost the entire 2048-node register.

**Consequence.** Sparse/local behavior is a measured regime, not a universal theorem. RTL scheduling must handle long cascades.

## 2. Order is not canonical additive value

**Definition.** A language object has both a physical canonical state/address and an ordered structural coordinate.

**Necessity.** `A+B=B+A`; therefore a pure additive canonical landing cannot distinguish `ABC` from permutations that have the same components.

**Construction.** Small-object `fold_ordered` uses an injective ordered pair coordinate. Corpus memory uses a scalable parent-pointer trie: every observed ordered path receives a stable memory-node ID and Zeckendorf address. The path can be reconstructed exactly from parent pointers.

**Proposition.** Tested permutations remain structurally distinguishable even when physical additive landings collide.

**Demonstration.** `test_theorem_b_ordered_representation` and memory reconstruction tests.

**Counterexample.** Earlier hierarchy experiments showed extensive collisions when only final additive value was retained.

**Consequence.** State, ordered provenance, and associative memory are separate objects. The final physical state is not claimed to losslessly contain arbitrary history by itself.

## 3. Delta mechanics and scheduling

**Definition.** A candidate token is a sparse Fibbinary perturbation `D` applied to canonical state `N`. A legal schedule partitions/orders the active delta positions and settles after each legal phase.

**Necessity.** Equal semantic value can be physically realized through different transient paths.

**Construction.** `compare_schedules` evaluates simultaneous, low-to-high, and high-to-low schedules. The language resolver may use measured logical work as a deterministic tiebreak after structural support.

**Proposition.** Legal tested schedules preserve the same final canonical state while exposing different physical-work proxies.

**Demonstration.** `tests/parity/test_schedule_semantics.py`; historical delta-mechanics sweeps are retained under `legacy/`.

**Counterexample.** Logical activity is not joules. It cannot be promoted to a hardware energy claim without switching/power measurement.

**Consequence.** Semantic resolution and physical realization path are separable. Scheduling is a first-class optimization variable.

## 4. Language memory

**Definition.** Memory is the accumulated ordered relation induced by observed language. The current implementation is an exact ordered context trie with continuation support counts and stable CASLO node addresses.

**Necessity.** Generation requires reachable continuations and exact reconstruction of the context relation used to retrieve them.

**Construction.** Streaming observation updates context nodes without changing prior semantics. Retrieval searches from deepest admitted suffix context toward root fallback.

**Proposition.** Changing relevant context can change the reached node/candidate set; node paths are exactly reconstructible.

**Demonstration.** `tests/memory/`.

**Counterexample.** The current exact suffix depth is bounded by `max_context`. It does not yet prove 2K/8K/128K hierarchical recall.

**Consequence.** The next unresolved proposition is hierarchical memory compression/retrieval that makes distant structure reachable without scanning all tokens.

## 5. Generation law

The currently executable law is:

```
retrieve(S,M) -> C
interact(S,c) -> {legal schedule realizations}
Resolve -> max context compatibility, max structural support,
           then minimum logical activity/cycles, then token ID
Commit -> chosen scheduled Fibbinary perturbation
```

There are no logits or sampling in this reference resolver. Counts are observational support, not normalized probabilities.

**Proposition.** Identical state and memory produce identical continuation and next state.

**Demonstration.** `tests/generation/test_lm_generation.py`.

## 6. Replay

Every generation step records retrieval, all candidate interactions, winner, schedule, low-level physical events, and committed state checksum. Replay re-applies the exact chosen token/schedule and checks every committed hash.

**Proposition.** Replay reproduces the tested committed trajectory exactly.

## 7. Tensor realization

The tensor layer is intentionally the same semantics, not a second model. It uses integer PyTorch tensors for Zeckendorf encode/decode/canonicalization/fold and deterministic resolver parity. Current implementation is `int64`, so its safe Fibonacci width is limited by machine integer range.

**Open work.** Packed multiword bitplanes for arbitrary 2048-wide tensor states and GPU execution on a CUDA-equipped runtime.

## 8. FPGA realization

The live suite already defines framed trace transport, CRC, audit, replay, simulator transport, browser cascade view, and UART shell. `rtl/caslo_lm_canonicalizer.sv` adds a serial semantic canonicalizer derived directly from the local laws. It is written to expose rule firings to the existing trace tap.

**Current limitation.** No HDL compiler or board is present in this runtime; source is not claimed as synthesized/timing-closed. Three-way parity remains incomplete until RTL simulation is executed against shared vectors.

## Single most important unresolved proposition

Can hierarchical CASLO memory retain and retrieve causally relevant distant structure at 2K, 8K, 32K, and 128K contexts with structural work growing materially slower than naive token traversal, while preserving deterministic generation and replay?


# Hyperscale hierarchical context construction

## DEFINITION
A long context is represented actively by a bounded live suffix and a fanout hierarchy of completed span summaries. The append-only source stream remains the reconstruction authority. Sparse ordered relations promoted into a summary retain their source position and exact ordered key.

## NECESSITY
The prior bounded suffix trie could prove constant local lookup work but could not make a token millions of positions back alter generation unless the relevant structure reappeared inside the bounded suffix. Increasing `max_context` directly would multiply storage/work rather than derive a long-context law.

## CONSTRUCTION
`HierarchicalContext` folds fixed-size token blocks into level-0 nodes and recursively merges `fanout` adjacent nodes. Pending roots partition completed history. `HierarchicalCASLOModel` keeps only a bounded suffix for local memory and queries promoted context relations when the current query structure addresses one. Bulk prompt priming constructs the exact additive physical landing by confluence; the emitted step uses the ordinary candidate interaction, schedule selection and trace-producing commit.

## PROPOSITION
For the tested ordered-associative grammar, a relation at the beginning of a context can determine the generated next token after tens of millions of intervening tokens without scanning the intervening history at query time.

## DEMONSTRATION
The current runtime passed contexts through 67,108,864 tokens. At that scale the fixed-64-fact benchmark built 279,620 hierarchy nodes, had four active level-4 roots, touched four roots to retrieve the target, and resolved the expected token. The integrated `HierarchicalCASLOModel` independently primed 67,108,864 tokens, retained six live-tail tokens, retrieved the same distant relation through four roots, and committed the expected next token through the evidence-grade canonicalizer. Ordered-key reversal remained distinct.

## COUNTEREXAMPLE / LIMIT
The promoted relation is currently explicit in the synthetic associative grammar. This does not establish that generic natural-language/FineWeb semantics can be summarized into the same sparse relation set, nor does it establish 64M-token held-out language quality. Full evidence tracing for every prompt token is also intentionally not emitted in the bulk Python prime; the semantic landing is constructed by proven additive confluence and low-level dynamics are sampled/differential-tested.

## CONSEQUENCE
The bounded-suffix theorem is no longer the long-context frontier. The next theorem is generalized hierarchy construction: derive retrieval-relevant relations from natural-language observation itself and prove that distant held-out context changes correct generation while active work remains sublinear in total context.


# Natural-text hierarchical recall construction

## DEFINITION
A natural language observation is an exact lexical token stream plus automatically derived document, paragraph, and sentence spans. Each stored span has an ordered token interval, parent pointer, source identity, Zeckendorf node address, and an ordered lexical anchor.

## NECESSITY
The synthetic hyperscale theorem established that a promoted ordered relation can survive tens of millions of tokens, but it did not establish that ordinary text objects could enter the same retrieval→candidate→physical-commit path. A natural-text test must also prevent a nearby/local baseline from simply memorizing the answer.

## CONSTRUCTION
`ExactLexicalTokenizer` preserves exact text. `prepare_document` derives paragraph and sentence spans. `NaturalHierarchyMemory` stores document/paragraph/sentence provenance and exact ordered anchors. `CompactNGramMemory` is trained only on filler/control prose, excluding the Alice source. `NaturalHierarchicalCASLOModel` streams the source once, then millions of filler tokens, retrieves the source paragraph from the final query anchor, merges that hierarchy continuation with local candidates, runs `interact_candidate`, compares legal schedules, resolves, commits through `caslo_live.Canonicalizer`, and records trace events.

## PROPOSITION
For the tested exact ordered natural-text anchor, a source passage observed once at token 0 can determine recursive continuation after at least 64,009,978 intervening lexical context tokens, while every generated token remains integrated with the schedule-aware physical state machine.

## DEMONSTRATION
Runs at approximately 1M, 8M, 32M, and 64M lexical tokens all produced the same 80-token source continuation exactly and ended in the independently expected Fibbinary physical state. At 64M the first hierarchy candidate was `and` at structural depth 31; local candidates `not` and backtick were depth 2. The selected `and` schedule was low-to-high with activity proxy 22, 4 cycles, 4 rules and 8 touched positions; all three legal schedules landed on the same canonical next state. See `results/NATURAL_LONG_CONTEXT_REPORT.md`.

## COUNTEREXAMPLE / LIMIT
The lookup key is an exact ordered lexical anchor. Therefore this is not evidence of paraphrase understanding, learned semantic similarity, or held-out FineWeb language quality. The filler corpus is real prose repeated for distance. It also does not measure joules.

## CONSEQUENCE
The next proposition is no longer merely “can ordinary text use the hierarchy?” It can, under exact ordered anchors. The frontier is to derive sparse retrieval relations from corpus structure/semantics itself—sentence/paragraph/entity/key-value/repetition relations—then measure held-out natural-language quality, active memory work, physical candidate work, and reference/tensor/RTL/FPGA parity.

## Proposition — non-exact structural retrieval over natural language

**DEFINITION.** A structural-semantic query is represented by deterministic integer evidence over normalized content terms, named spans, numeric tokens, adjacent content relations, relative term order, and its CASLO hierarchy path. Candidate discovery is performed through inverted indices over unique sentence/paragraph structures.

**NECESSITY.** Exact ordered lexical anchors proved long-range retrieval but cannot establish paraphrase or semantic-structural recall. A query must be able to locate a distant source when its token sequence was never observed verbatim.

**CONSTRUCTION.** `StructuralSemanticIndex` indexes unique `NaturalHierarchyMemory` sentence/paragraph templates. `NaturalHierarchicalCASLOModel.activate_semantic_recall()` converts the winning structural match into a continuation cursor beginning after the matched sentence. Local n-gram memory remains a competing control and never observes the FineWeb source examples.

**PROPOSITION.** A non-exact paraphrase query can select a distant natural-language structure and thereby alter deterministic generation without scanning the intervening token history.

**DEMONSTRATION.** Four real `HuggingFaceFW/fineweb` Dataset Viewer examples were inserted once before repeated CASLO prose filler. At 64,003,135 lexical tokens, all four unseen paraphrase queries returned their intended FineWeb template at top-1 while exact-anchor lookup returned false. The main query retrieved the source paragraph at token 0 and generated its full 72-token remainder exactly; independent physical replay matched. The first hierarchy continuation `Or` had structural depth 16 and, at the 64M landing state, selected high-to-low delivery with activity proxy 13, two cycles, two rewrites and five touched positions.

**COUNTEREXAMPLE / LIMIT.** The semantic search surface in this run contains 2,424 unique structures derived mostly from repeated local project prose plus four FineWeb examples. This is not representative of a full FineWeb shard and the scoring law is lexical/structural rather than a learned embedding or general semantic representation.

**CONSEQUENCE.** Exact-prefix lookup is no longer necessary for the demonstrated long-range continuation. The next unresolved proposition is whether a corpus-scale learned structural relation law preserves useful retrieval and held-out language quality on a representative FineWeb shard while keeping active query work sublinear in context.

---

## Recursive multi-evidence answer construction

### DEFINITION

A recursive evidence relation is an ordered composition of independently retrieved evidence leaves whose derived relation is represented by canonical state transitions rather than only by host-language arithmetic.

### NECESSITY

Extractive QA can answer facts already present in one passage, but it does not demonstrate construction of a new answer from multiple memories. A compositional model must expose what state transition created the new relation.

### CONSTRUCTION

For the first theorem, retrieve two exact numeric quantities from independent evidence records. Preserve their order with `fold_ordered`. Let the smaller value initialize comparison state `C_0`; initialize difference state `D_0=0`. Recursively inject one `F2` unit into both canonical states until `C` reaches the larger value:

`C_(k+1)=Can(C_k+F2)` and `D_(k+1)=Can(D_k+F2)`.

Render the answer from the two evidence leaves and final `D` state. Recursively commit every answer token through the standard schedule-aware candidate interaction.

### PROPOSITION

For admitted nonnegative integer evidence leaves `a<=b`, the recursion terminates after `b-a` calls, `C` lands at `Zeck(b)`, and `D` lands at `Zeck(b-a)`.

### DEMONSTRATION

On the expanded 64-record runtime FineWeb evidence surface, the main comparison retrieved 47 nations and 20 experiments from different shards. Starting at `C0=Zeck(20)=101010`, `D0=0`, exactly 27 recursive transitions produced `C27=Zeck(47)=10100000` and `D27=Zeck(27)=1001001`. A batched `27*F2` confluence control landed at the same canonical 47 state. Four curated cross-shard compositions passed. Recursive answer-token commitment matched an iterative loop at every intermediate canonical state. See `results/RECURSIVE_QA_FINEWEB64_REPORT.md`.

### COUNTEREXAMPLE / BOUNDARY

The grammar currently handles only a numeric comparison relation. Unit stepping is transparent but is not an efficient subtraction algorithm. The runtime expansion uses viewer-derived summaries, not raw FineWeb parquet shards. No physical FPGA capture exists for the recursive composition path.

### CONSEQUENCE

CASLO has crossed from evidence extraction to a tested form of novel multi-evidence answer construction in which the derived relation itself has an inspectable bit-state trajectory. The next missing definition is a typed heterogeneous relation algebra for entities, times, locations, quantities, and causal links with contradiction-preserving composition.
