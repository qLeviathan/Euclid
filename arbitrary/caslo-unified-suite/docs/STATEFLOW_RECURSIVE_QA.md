# CASLO Recursive Multi-Evidence QA Stateflow

## Proposition under test

Can CASLO construct a new, evidence-grounded answer from two independently retrieved corpus facts while representing the relation itself as recursive canonical Fibbinary state dynamics?

The current proved grammar is deliberately narrow:

```text
Which number is larger: A or B, and by how many?
```

This is not general reasoning. It is a falsifiable construction theorem with exact intermediate state.

## Runtime corpus

`data/fineweb_runtime64_manifest.json` expands the FineWeb evidence surface available in this runtime from 14 records / 4 logical shards to 64 records / 9 logical shards. Fifty added records are short provenance-preserving summaries derived from visible `HuggingFaceFW/fineweb` `sample-100BT` Dataset Viewer snippets. They are **not** raw parquet shards and must never be reported as such.

## Complete data/function flow

```text
CorpusRecord[64]
    |
    v
ExactLexicalTokenizer.fit()
    |
    v
prepare_document()
    |
    v
NaturalHierarchyMemory.observe_document()
    |
    +--> paragraph nodes
    +--> sentence nodes
    +--> ordered anchors/provenance
    |
    v
StructuralSemanticIndex.build()
    |
    v
compound question
    |
    v
RecursiveStateAnswerer.ask()
    |
    +--> split into subquestion A
    |       |
    |       v
    |   CASLOQuestionAnswerer.ask(physicalize=False)
    |       |
    |       v
    |   Evidence A -> quantity A -> Zeckendorf bits
    |
    +--> split into subquestion B
            |
            v
        CASLOQuestionAnswerer.ask(physicalize=False)
            |
            v
        Evidence B -> quantity B -> Zeckendorf bits

Evidence A + Evidence B
    |
    v
fold_ordered(A,B)
    |
    +--> ordered semantic structural id
    +--> physical fold trace
    |
    v
recursive relation construction

C_0 = Zeck(min(A,B))
D_0 = Zeck(0)

for recursive depth k:
    C_(k+1) = Can(C_k + F2)
    D_(k+1) = Can(D_k + F2)

stop when C_k = Zeck(max(A,B))

Then:
    D_k = Zeck(max(A,B)-min(A,B))
```

The number of recursive transitions and the decoded difference accumulator must agree. The final comparison state is independently checked against a batched transient perturbation:

```text
Can(Zeck(min) + difference * F2) == Zeck(max)
```

This is a confluence control: same arithmetic landing, potentially different physical realization path.

## Measured example

Question:

```text
Which number is larger: nations at the Nuclear Security Summit or experiments in the Magic School Bus polymer science kit, and by how many?
```

Independent retrieved leaves:

```text
A = 47 nations
Zeck(A) = 10100000
source shard = fineweb-viewer-preview-news

B = 20 experiments
Zeck(B) = 101010
source shard = fineweb-runtime-science_health
```

Ordered fold:

```text
semantic structural id = 9496
physical fold bits = 100010101
4 rewrite rules
3 cycles
9 touched positions
```

Recursive comparison/difference construction:

```text
C0 = 101010  = 20
D0 = 0       = 0

C1 = 1000000 = 21
D1 = 1       = 1

...

C27 = 10100000 = 47
D27 = 1001001  = 27
```

Measured work:

```text
27 recursive calls
comparison path: 28 rules, 28 cycles, 73 touched-position sum
difference accumulator: 24 rules, 24 cycles, 65 touched-position sum
```

Independent batch control:

```text
Can(20 + 27*F2) = 10100000 = 47
41 rules
35 cycles
8 unique touched positions
semantic landing equal = true
```

The two paths are **not** an energy comparison: touched-position sum and unique touched positions are different metrics, and neither is joules.

## Novel answer construction

The relation state renders:

```text
Nations at the nuclear security summit is larger: 47 versus 20, a difference of 27.
```

This exact sentence is not copied from either evidence record. Its numeric relation comes from the explicit recursive difference state `1001001`.

The answer is then recursively committed one lexical token at a time:

```text
A_(t+1) = Can(A_t + Delta(token_t, selected_schedule_t))
```

For the measured answer:

```text
32 lexical tokens
86 rewrite rules
79 simulated canonicalization cycles
216 touched-position sum
```

The recursive token commit is differential-tested against an ordinary iterative loop using the same candidate interaction and schedule chooser; every intermediate `after_bits` state must match exactly.

## FPGA continuation

The recursive software construction does not create a separate hardware model. Each token transition already resolves to the same hardware contract:

```text
current canonical N
+ token Delta
+ selected legal schedule
    |
    v
RTL canonicalizer / scheduler
    |
    v
trace FIFO -> CRC -> UART
    |
    v
physical FPGA capture
```

Acceptance condition:

```text
N'_FPGA == N'_reference
```

The recursive relation engine can later be lowered into hardware primitives, but no physical-FPGA claim is made until a board capture exists.

## Current boundary

This proves a narrow compositional rule over two numeric evidence leaves. It does not prove unrestricted arithmetic reasoning, general multi-hop natural-language reasoning, or representative FineWeb QA quality. The next theorem should recurse over **heterogeneous relation nodes** (entity, time, quantity, location, causal relation) and require clause-level evidence provenance for a genuinely multi-clause answer.
