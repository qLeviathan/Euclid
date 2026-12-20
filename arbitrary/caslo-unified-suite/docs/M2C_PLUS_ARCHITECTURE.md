# CASLO M-2C+ — full three-domain architecture

## 1. What M-2 proved, and what it did not

The frozen M-2 record is retained unchanged:

```text
finite prompt-local deterministic resolver => eventual attractor
```

It characterized arbitration over a finite live graph. It did not implicate the canonical Fibonacci dynamics. The full system therefore keeps M-2 as an immutable control and adds the two missing memory domains rather than patching the observed loop in place.

## 2. State and event law

The active computation is

```text
X_t = (N_t, history_t, proof_t, trace_t)
E_t = (candidate token, domain evidence, Δ_t, schedule_t)
T(X_t,E_t) -> X_(t+1)
```

with the physical landing

```text
N_(t+1) = Can(N_t + Δ_t)
```

and exact information order/provenance retained outside the commutative landing state.

## 3. Three memory domains

### Domain 1 — LIVE / WORKING

`FrozenLiveOverlay`

- prompt-local exact transitions
- bounded, transient
- never silently rebuilt in the frozen M-2 control
- carries the measured attractor behavior

### Domain 2 — EXACT CORPUS

`CorpusPack`

- one DOCSEP-aware token sequence
- forward exact FM index
- reverse exact FM index
- exact occurrence counts
- exact continuation histograms
- exact source locators
- exact novelty `FMCount(window)==0`
- root pool only when all exact primary domains are empty

The reference pack in this release uses an in-memory prefix-doubling suffix-array builder so it can be differentially tested here. It is **not** a replacement for the estate's already-measured `euclid/memory/fmindex.py` bit-plane implementation. Production full-FineWeb construction should preserve the same query contract while using external-memory BWT construction and compressed rank/select structures.

### Domain 3 — STRUCTURAL / REASONING

Two currently executable routes share this domain:

1. `StructuralBridge`: deterministic hierarchy/semantic retrieval used as an orbit-triggered free-generation experiment.
2. `RecursiveTypedRelationAnswerer`: typed evidence -> compact parent-pointer proof DAG -> recursively constructed answer.

No proof history is recursively embedded in one giant arithmetic integer. A compact proof-node address says *where* reasoning is; parent pointers say *how it arrived there*.

## 4. Arbitration policies

### Frozen control

`frozen_m2_live_first`

```text
LIVE first -> exact CORPUS second -> root POOL only on empty
```

Reasoning is intentionally ignored. This is the baseline, not the desired final law.

### v1 experiment

`tri_domain_v1`

```text
supported typed proof obligation -> serve reasoning cursor
otherwise LIVE ∪ exact CORPUS -> existing structural/support/physical resolver
if orbit repeats and corpus-backed escape exists -> prefer corpus-backed escape
POOL only if all primary domains are empty
```

### v2 experiment

`tri_domain_v2_structure_escape`

Adds one rule:

```text
if resolver state repeats and no typed proof is active:
    open one previously unused provenance-backed hierarchy continuation
```

The structural bridge is not claimed solved. It is a falsifiable attempt to make domain 3 participate in free generation rather than only in explicit QA.

## 5. Why every token won

Every M-2C+ trace row records:

- live exact order and candidate counts
- FM exact order, interval and located source spans
- structural/typed proof evidence when present
- all unique candidates and their domain membership
- semantic depth/support used by the resolver
- the explicit arbitration reason string
- all legal schedule measurements
- winning schedule
- full R1/R3 physical event trace
- before/after canonical bits and state CRC
- novelty as four separate coordinates: training, prompt, state, relation
- orbit state, previous occurrence and period when repeated

This lets a loop autopsy ask whether a token came from a closed prompt graph, an exact corpus interval, a hierarchy bridge, or a typed proof—and independently how that token was physically realized.

## 6. Full FineWeb pack target

The corpus is compiled, never copied into a resident model:

```text
FineWeb parquet / source store
        |
        v
Tier 0 provenance manifest
        |
        v
DOCSEP token stream (build authority; may be retired after final compressed index)
        |
        +--> forward global BWT / FM or r-index
        +--> reverse global BWT / FM or r-index
        +--> sampled source/document locator
        |
        +--> sentence/paragraph/document hierarchy compiler
        +--> typed relation CSR + delta-coded evidence postings
        +--> compact proof-node store
```

### Important compaction change for the final full-corpus pack

The measured estate bit-plane calibration at 32M is `7.306 B/token` including a `2 B/token` token tape plus both FM directions. That is a calibration point, not the compactness finish line. A full corpus build should test whether the post-build tape can be retired because a bidirectional compressed BWT plus locate/extract samples is itself an exact text representation. The byte ledger therefore has two configurations:

```text
BUILD / DEBUG: tape + fwd + rev + locators + structure
DEPLOY:        compressed fwd + compressed rev + locators + structure
               (retain tape only if measured query/source-extraction cost justifies it)
```

No byte prediction is admitted until the 10BT compiler measures it.

### Physical sharding without semantic sharding

The desired full-FineWeb object is one logical index even when stored in many files. BWT/rank blocks may be physically partitioned, but query semantics must not scan thousands of independent shard indexes. The global C/rank directory routes a band to the required compressed blocks; document/source locators recover the originating shard afterward.

## 7. Measured M-2C+ result in this runtime

Data fixture: 84 evidence records / 10 logical shards / 3,584 lexical tokens. This is a mechanism fixture, not a FineWeb-scale benchmark.

Exact substrate checks:

- 21,018 / 21,018 candidate-dictionary parity
- 3,239 / 3,239 novelty membership parity
- 10,000 / 10,000 random three-pass arithmetic checks

Free-run six-prompt calibration:

| policy | looped | median first repeat | mean distinct states | training-novel | prompt-novel | state-novel |
|---|---:|---:|---:|---:|---:|---:|
| frozen M-2 | 6/6 | 33 | 42.5 | 0.234 | 0.270 | 0.332 |
| tri-domain v1 | 5/6 | 34 | 73.3 | 0.160 | 0.751 | 0.573 |
| tri-domain v2 | 5/6 | 34 | 86.2 | 0.181 | 0.766 | 0.673 |

Interpretation: removing unconditional live priority and opening hierarchy paths expands explored resolver state substantially, but neither experimental law solves free-run looping on this small fixture. That failure remains visible.

Typed/proof mode:

- 8/8 constructed answers emitted exactly
- same Knox question with reasoning disabled produces a different unrelated pool continuation
- first reasoning token carries the six-relation proof, exact source evidence, arbitration reason, three schedule measurements, and full physical event trace

This is the strongest currently integrated three-domain result: domain 3 is causally decisive when a proof obligation exists; domain-3 participation in unconstrained free prose remains open.

## 8. Gates before calling the full design complete

1. Mount the estate `corpus.bits`/DOCSEP stream and frozen M-2 trace; replay 1,596/1,596 long-term rows through the pack adapter.
2. Compile a true FineWeb 10BT DOCSEP pack from parquet/source stream and record the complete byte table.
3. Compile hierarchy + relation + proof tiers over that same document-separated stream.
4. Run M-2 frozen, v1 and v2 on the same held-out prompts and report all four novelty coordinates plus orbit periods.
5. Extend domain 3 from curated typed grammar to derived open-domain relation extraction.
6. Run Python = RTL = ECP5 = iCE40 semantic parity on the selected final arbitration law.
7. Only after synchronized power capture report joules/token.
