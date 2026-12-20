# CASLO Evidence-First Question Answering

## Purpose

The QA layer turns the long-context structural memory into an interrogable system without introducing an opaque answer model.

The first theorem is deliberately conservative:

> An answer is emitted only when a retrieved sentence/paragraph in indexed data supports it. The answer is an extractive span or evidence sentence, and every question/answer token can be replayed through the same schedule-aware Fibbinary physical fabric.

This is not yet an abstractive chat model. That restriction is intentional: it gives CASLO a ground-truth evidence path before synthesis is added.

## Stateflow

```text
FineWeb Viewer slices / JSONL / local reports
                |
                v
          CorpusRecord[]
                |
        load_manifest()
                |
                v
     ExactLexicalTokenizer.fit()
                |
                v
       prepare_document()
                |
                v
 NaturalHierarchyMemory.observe_document()
  document -> paragraph -> sentence provenance
                |
                v
 StructuralSemanticIndex.build()
  term_index / entity_index / document frequency
                |
                +-----------------------------------+
                |                                   |
                |                              USER QUESTION
                |                                   |
                |                          classify_question()
                |                                   |
                |                          QuestionIntent
                |                                   |
                |                    physicalize(question tokens)
                |                                   |
                |                          N + question Δ
                |                                   |
                |                    schedule-aware canonicalize
                |                                   |
                |                                   v
                +--------------------------> index.retrieve()
                                                    |
                                                    v
                                              Evidence[]
                                                    |
                                              support_gate()
                                             /              \
                                       insufficient        supported
                                           |                  |
                                           v                  v
                              "Not supported by       extract_answer()
                                indexed data"               |
                                                             v
                                                      AnswerCandidate[]
                                                             |
                                                    deterministic rank
                                                             |
                                                             v
                                                        answer text
                                                             |
                                                   physicalize(answer)
                                                             |
                                         simultaneous / low->high / high->low
                                                             |
                                                             v
                                               canonical CASLO state N'
                                                             |
                                                   TraceEvents / replay
                                                             |
                                                             v
                                                           QAResult
```

## Data structures

### `CorpusRecord`

One source document and its provenance:

- `record_id`
- `title`
- `text`
- `source`
- `shard_id`
- source metadata

The QA layer does not care whether the record came from a Dataset Viewer slice, JSONL shard, local report, or future parquet preprocessing.

### `NaturalHierarchyMemory`

Persistent linguistic provenance:

- document node
- paragraph nodes
- sentence nodes
- token ranges
- parent/child relations
- Zeckendorf node addresses

### `StructuralSemanticIndex`

Active retrieval surface:

- normalized content terms
- named spans
- numbers
- adjacent term relations
- relative term order
- inverted term/entity indices
- document frequencies

No embeddings, cosine similarity, learned dense vector, external language model, or floating probability is used by this retrieval layer.

### `QuestionIntent`

Deterministically classifies question shape:

- `who`
- `when`
- `where`
- `why`
- `quantity`
- `event`
- `project`
- `schedule`
- `which`
- `what`

### `Evidence`

A retrieved corpus record with:

- hierarchy node
- source template
- shard
- semantic score/depth
- matched terms/entities
- exact evidence text

### `AnswerCandidate`

An extractive answer span plus:

- evidence node
- extraction mode
- semantic score
- semantic depth
- answer-type compatibility
- deterministic total ordering

### `QAResult`

Final auditable object:

- question
- supported/unsupported
- answer
- intent
- ranked evidence
- answer candidates
- physical question/answer trace

## Physical realization

Questions are not merely strings passed around the host. In evidence mode the question tokens are appended to the CASLO physical state. The selected answer tokens are then committed through the same three schedule candidates used elsewhere:

```text
current N + token Δ
      |
      +-- simultaneous
      +-- low_to_high
      +-- high_to_low
      |
      v
same semantic landing N' required
      |
lowest tested physical realization selected
```

The software trace is the exact bridge to the existing UART/FPGA harness.

## Current runtime example

Question:

```text
How many hierarchy nodes were used in the 67 million token run?
```

Retrieved evidence includes the hyperscale/final reports containing both the 67,108,864-token context and the hierarchy-node count.

Resolved answer:

```text
279,620
```

Unsupported control:

```text
What is the capital of Mars?
```

Result:

```text
Not supported by indexed data.
```

That abstention is a required behavior, not an error.

## Multi-shard ingestion

`scripts/fetch_fineweb_viewer_shards.py` can materialize arbitrary public FineWeb Dataset Viewer offset blocks as independent JSON shards, up to the Viewer endpoint's per-request row limit. `data/qa_available_manifest.json` demonstrates the common manifest format used by QA.

For a machine with full dataset access, preprocess parquet shards into the same `CorpusRecord`/JSONL contract. The retrieval/model code should not change.

## Next QA theorem

Move from single-evidence extractive answers to **multi-evidence composition** while keeping the evidence contract:

```text
question
 -> retrieve evidence A/B/C
 -> resolve compatible facts
 -> compose answer only from supported facts
 -> attach sentence-level provenance for every answer clause
 -> physically realize answer
 -> replay
```

Evaluation should separate:

- retrieval recall
- evidence precision
- answer exactness/F1
- abstention precision/recall
- multi-hop accuracy
- number of semantic records touched
- physical answer-transition work
