# CASLO Typed Relation Composition — FineWeb Runtime-84 Report

## Result

The runtime now executes typed recursive relation composition over **84 distinct evidence records across 10 logical shards**. Twenty added records are concise provenance-preserving summaries derived from publicly visible `HuggingFaceFW/fineweb_100BT` Dataset Viewer rows; they are not downloaded parquet documents.

The 84-record graph contains:

- **484 typed/provenance relations**
- **103 subjects**
- **367 objects**
- **49 predicates**
- **84 source records**
- **10 source shards**

Graph construction took about **16 ms** in the measured run and peak process RSS for the complete benchmark was about **122 MiB**.

The repository is **44/44 tests passing** after this integration.

## Expansion control

Four questions were chosen whose evidence exists only in the new FineWeb-100BT viewer slice.

| Question family | 64-record build | 84-record build |
|---|---:|---:|
| Knox College / Lincoln Studies Center | unsupported | supported |
| Intel Wireless Energy Resonant Link | unsupported | supported |
| Missouri champion steer | unsupported | supported |
| private-vs-public central-city school share | unsupported | supported |

The corpus expansion therefore changes the set of answerable questions rather than only increasing an internal count.

## Typed relation benchmark

Eight curated typed-composition controls passed **8/8**:

1. Cloud Programmability Division → Microsoft → Reactive Extensions → asynchronous/parallel programming.
2. Philadelphia commuter-rail battery → location → braking charge event → stored energy → acceleration reuse event.
3. Knox College → fifth Lincoln-Douglas debate → Lincoln/1860 → Lincoln Studies Center → Rodney Davis / Douglas Wilson.
4. Justin Rattner → Wireless Energy Resonant Link → Intel → 2008 developer forum → 2050 elimination targets.
5. Grand Champion Steer → Bailey Dent → 1,325 pounds → $20,000 → Edward Jones & Associates → University of Missouri-Columbia.
6. private-school 42% vs public-school 24% central-city shares → explicit recursive F2 difference state = 18.
7. The Miracle Worker dates corroborated independently across two logical shards.
8. Pneumonia Severity Index / CURB-65 / SMART-COP intersection corroborated across two logical shards.

These are mechanism controls, not a claim of general 100% QA accuracy.

## Actual text example

Question:

> What did Knox College host in the Lincoln-Douglas story, when did it honor Lincoln, and who directs its Lincoln Studies Center?

Evidence record:

> Knox College hosted the fifth Lincoln-Douglas debate, honored Lincoln in 1860, and houses the Lincoln Studies Center directed by Rodney Davis and Douglas Wilson.

Derived typed leaves:

```text
R1  Knox College --hosted-------> fifth Lincoln-Douglas debate
R2  Knox College --honored------> Abraham Lincoln
R3  Knox College --honor_year---> 1860
R4  Knox College --houses-------> Lincoln Studies Center
R5  Lincoln Studies Center --directed_by--> Rodney Davis
R6  Lincoln Studies Center --directed_by--> Douglas Wilson
```

Constructed answer:

> Knox College hosted the fifth Lincoln-Douglas debate, honored Abraham Lincoln in 1860, and houses the Lincoln Studies Center, directed by Rodney Davis, Douglas Wilson.

The answer is recursively committed as 54 lexical token events through the normal CASLO scheduler/canonicalizer.

## Scalable proof-state addressing

A genuine counterexample occurred during this experiment. Repeatedly applying Cantor pairing directly to full relation identifiers caused the semantic address to grow too rapidly and eventually exceed the fixed-width physical fold representation on deeper proofs.

The scalable construction is now:

```text
proof node address = compact canonical integer / Zeckendorf address
proof identity      = (parent_node_id, relation_id)
full explanation    = append-only parent-pointer provenance DAG
```

For the six-relation Knox proof:

```text
P1 id=1 bits=1     <- R1
P2 id=2 bits=10    <- P1 + R2
P3 id=3 bits=100   <- P2 + R3
P4 id=4 bits=101   <- P3 + R4
P5 id=5 bits=1000  <- P4 + R5
P6 id=6 bits=1001  <- P5 + R6
```

This is the CASLO two-address-book principle applied to reasoning: the canonical node tells where the proof currently is; parent pointers tell exactly how it arrived there.

## Proof-state scale stress

All **484 real relation leaves** were fed through the proof-state/physical-event stress path. This is an ordered evidence-bundle stress, not a claim that all 484 relations form one semantically connected chain.

| Relation events | Proof address digits | Wall time | Physical cycles | Rules | Touched-position sum |
|---:|---:|---:|---:|---:|---:|
| 1 | 1 | 0.0045 s | 0 | 0 | 23 |
| 4 | 3 | 0.0185 s | 0 | 0 | 98 |
| 8 | 5 | 0.0375 s | 0 | 0 | 204 |
| 16 | 6 | 0.0771 s | 0 | 0 | 408 |
| 32 | 7 | 0.2264 s | 99 | 542 | 1,323 |
| 64 | 9 | 0.5251 s | 359 | 2,035 | 3,513 |
| 128 | 10 | 1.2032 s | 859 | 4,945 | 8,032 |
| 256 | 12 | 2.3441 s | 1,827 | 10,722 | 17,055 |
| 484 | **13** | **4.4446 s** | **3,593** | **20,868** | **32,996** |

The semantic proof address remains compact because it indexes a proof node rather than recursively embedding the full history inside a single integer.

## Typed + numeric recursion example

Question:

> How many percentage points higher was the central-city share of private schools than public schools?

Typed retrieval:

```text
private schools --central_city_share_percent--> 42   Zeck = 10010000
public schools  --central_city_share_percent--> 24   Zeck = 1000100
```

The difference is then constructed as state dynamics rather than ordinary subtraction:

```text
cursor:     24 -> 25 -> ... -> 42
accumulator: 0 ->  1 -> ... -> 18
```

After exactly 18 F2 transitions:

```text
D18 = Zeck(18) = 101000
```

Constructed answer:

> Private schools had a 42% central-city share versus 24% for public schools, a difference of 18 percentage points.

## Current extraction boundary

The graph has two layers:

1. **Generic deterministic relations** for provenance, named spans, and quantities across every record.
2. **High-quality typed semantic rules** for the currently proven source patterns.

The second layer is still rule-derived and curated. It is not yet an automatically learned open-domain relation extractor. That is now the main semantic-scaling proposition.

## Physical interpretation

Every relation leaf and every emitted answer token can be realized as a Zeckendorf perturbation and passed through the canonicalizer. Physical counts remain activity proxies; they are not joules. Semantic order is intentionally not inferred from additive physical state alone.

## Reproduction

```bash
export PYTHONPATH=src:.
pytest -q
python -m caslo_lm.cli typed-qa-bench \
  --manifest data/fineweb_runtime84_manifest.json \
  --out results/typed_relation_fineweb84.json

python -m caslo_lm.cli typed-qa \
  --manifest data/fineweb_runtime84_manifest.json \
  --question "What did Knox College host in the Lincoln-Douglas story, when did it honor Lincoln, and who directs its Lincoln Studies Center?"
```

## Next proposition

Increase two axes independently:

- **corpus diversity:** 84 → 1K → 10K → 100K distinct FineWeb documents on a connected runtime;
- **reasoning graph complexity:** single relation → chain → branch → intersection → contradiction → numeric/state operation → recursively synthesized multi-clause answer.

The target invariant is that every answer clause has a replayable proof-DAG parent and every proof node has a compact canonical address plus a physical trace realization.
