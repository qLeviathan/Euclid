# CASLO Typed Relation QA — Complete Stateflow

## Data objects

`CorpusRecord` is the source observation with `record_id`, `shard_id`, text, title and provenance. `TypedRelation` is an evidence leaf `(subject, predicate, object, subject_type, object_type, source record, shard)`. `TypedRelationGraph` indexes relations by subject, predicate and object. `ProofNode` is represented in results as `{node_id, parent_node_id, relation_id}`. The node ID is the compact canonical address; the parent relation is the exact ordered provenance. `RelationStateStep` records the semantic proof-node bits and the physical before/after canonical states for one relation event. `TypedQAResult` contains the question, relation evidence, branches, recursive proof state, optional numeric state, constructed answer, and recursive answer-token commits.

## Functions

```text
load_manifest()
  -> CorpusRecord[]

build_typed_relation_graph(records)
  -> generic provenance/entity/quantity relations
  -> deterministic high-quality typed relations for proven patterns
  -> TypedRelationGraph

RecursiveTypedRelationAnswerer.ask(question)
  -> resolve proven typed query grammar
  -> retrieve relation branches
  -> recursive_relation_state(relations)
  -> optional numeric recursive state operation
  -> construct answer text
  -> _answer_commit(answer)
  -> TypedQAResult

recursive_relation_state(relations)
  P0 = null
  P(k+1) = ProofNode(parent=Pk, relation=R(k+1))
  semantic address = Zeckendorf(node_id)
  provenance = parent pointer + exact relation ID
  physical event = Delta(relation_id) -> Canonicalizer

_answer_commit(text)
  tokenize answer
  for each token:
      interact_candidate(current_state, token)
      compare simultaneous / low_to_high / high_to_low
      commit selected schedule
      emit canonical before/after state + cost counters
```

## Actual measured Knox example

Source text:

```text
Knox College hosted the fifth Lincoln-Douglas debate, honored Lincoln in 1860,
and houses the Lincoln Studies Center directed by Rodney Davis and Douglas Wilson.
```

Question:

```text
What did Knox College host in the Lincoln-Douglas story, when did it honor Lincoln,
and who directs its Lincoln Studies Center?
```

Typed leaves:

```text
R1 Knox College --hosted--> fifth Lincoln-Douglas debate
R2 Knox College --honored--> Abraham Lincoln
R3 Knox College --honor_year--> 1860
R4 Knox College --houses--> Lincoln Studies Center
R5 Lincoln Studies Center --directed_by--> Rodney Davis
R6 Lincoln Studies Center --directed_by--> Douglas Wilson
```

Recursive proof state:

```text
P1 = (parent 0, R1) -> canonical address 1
P2 = (parent 1, R2) -> canonical address 10
P3 = (parent 2, R3) -> canonical address 100
P4 = (parent 3, R4) -> canonical address 101
P5 = (parent 4, R5) -> canonical address 1000
P6 = (parent 5, R6) -> canonical address 1001
```

Constructed answer:

```text
Knox College hosted the fifth Lincoln-Douglas debate, honored Abraham Lincoln in 1860,
and houses the Lincoln Studies Center, directed by Rodney Davis, Douglas Wilson.
```

The answer is then recursively committed as 54 lexical events. The first measured events are:

```text
Knox     simultaneous  cycles 0  rules 0  touched 4
(space)  simultaneous  cycles 2  rules 2  touched 5
College  simultaneous  cycles 1  rules 1  touched 4
hosted   high_to_low   cycles 3  rules 3  touched 9
the      low_to_high   cycles 5  rules 5  touched 10
```

## Why parent-pointer proof state replaced recursive Cantor pairing

Recursive Cantor pairing of full relation IDs caused address growth that eventually exceeded the fixed-width fold. This was a useful counterexample. A proof is historical structure, so forcing the entire history into one arithmetic address is unnecessary. The compact proof node plus exact parent pointer is the derived representation.

This also maps naturally to hardware:

```text
proof node ID     -> small register / canonical address
parent relation   -> BRAM / trace DAG
relation event    -> canonicalizer input delta
physical counters -> trace FIFO
commit            -> replay assertion
```

## FPGA continuation

```text
TypedRelation / AnswerToken
        -> Zeckendorf event encoder
        -> candidate schedule lanes
        -> canonicalizer RTL
        -> trace tap
        -> FIFO
        -> CRC framing
        -> UART / faster transport
        -> host State Cascade
        -> exact replay / parity assertion
```

The semantic proof DAG and the physical event trace are synchronized but not conflated.
