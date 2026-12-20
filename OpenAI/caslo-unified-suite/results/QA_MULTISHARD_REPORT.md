# CASLO Multi-Shard Evidence-First QA Report

## Result

CASLO now exposes the indexed corpus as a deterministic evidence-first question-answering system. The QA path reuses the existing natural hierarchy, structural-semantic retrieval, schedule-aware Fibbinary interaction, canonical commit, trace, and replay machinery.

Current runtime benchmark:

- 10 logical source shards
- 20 indexed source records
- 15,324 lexical corpus tokens
- 885 hierarchy provenance nodes
- 865 active semantic index records
- 1,796 lexical vocabulary entries
- 17 benchmark questions
- 17/17 passed on the curated mechanism benchmark
- unsupported questions abstain with `Not supported by indexed data.`
- question and supported-answer tokens are physically event-sourced through the CASLO fabric

This is a mechanism/engineering benchmark, not a representative estimate of QA accuracy on FineWeb.

## What changed

### Multi-source corpus contract

`src/caslo_lm/corpus/shards.py` introduces `CorpusRecord` and a manifest loader. The QA model therefore consumes the same record abstraction whether the source is:

- a Hugging Face Dataset Viewer offset slice,
- JSON/JSONL generated from a larger shard,
- a local CASLO report,
- or, later, a streamed physical FineWeb parquet shard.

The retrieval/model layer does not depend on which transport supplied the text.

### Evidence-first QA

`src/caslo_lm/qa/` implements:

1. deterministic question-intent classification;
2. structural-semantic retrieval over sentence/paragraph hierarchy;
3. a support/ambiguity gate;
4. evidence-bounded answer extraction;
5. explicit abstention when the indexed corpus does not support the answer;
6. physical event sourcing of question and answer tokens;
7. schedule comparison and canonical commit through the normal CASLO frontier.

No dense embedding, cosine similarity, logits, or external answer model is used by this QA path.

## Example

Question:

```text
How many hierarchy nodes were used in the 67 million token run?
```

The retriever finds the hyperscale evidence row containing:

```text
67,108,864 context tokens ... Hierarchy nodes: 279,620
```

Resolved answer:

```text
279,620
```

The physical question/answer path emitted 27 token events in the measured run:

- 24 question tokens
- 3 answer tokens
- 87 simulated stabilization cycles
- 111 rewrite rules
- 257 touched-position events summed across commits

These are logical activity measurements, not joules.

Unsupported control:

```text
What is the capital of Mars?
```

Result:

```text
Not supported by indexed data.
```

## Current benchmark questions

The current suite covers:

- people / `who`
- dates / `when`
- locations / `where`
- reasons / `why`
- quantities
- named projects
- events
- schedules
- generic evidence-sentence answers
- unsupported abstention

The sources include cached public FineWeb viewer examples, clearly marked public-viewer-derived preview summaries, and independent CASLO experiment/report shards. The manifest deliberately excludes the QA final report itself to avoid answer leakage.

## FineWeb scaling path

There are two distinct shard concepts and reports must keep them separate.

### Viewer sampling shards

`scripts/fetch_fineweb_viewer_shards.py` accepts reproducible offset blocks and materializes each block as an independent JSON shard. This is useful for quickly increasing semantic diversity across distant parts of FineWeb.

Example:

```bash
python scripts/fetch_fineweb_viewer_shards.py \
  --blocks '0:100,100000:100,1000000:100,10000000:100,100000000:100,1000000000:100'
```

### Physical parquet shards

On a connected machine with parquet support, physical FineWeb parquet files should be streamed into the same `CorpusRecord` contract. Begin with 1, 4, 16, then 64 physical shards and measure semantic diversity rather than duplicating context.

## QA progression

The next proof ladder is:

1. direct single-evidence factual QA;
2. unseen paraphrase QA;
3. repeated-entity disambiguation;
4. two-evidence composition;
5. conflicting-source / uncertainty handling;
6. provenance-constrained abstractive generation.

For composed answers, every answer clause must retain links to the sentence/paragraph evidence that licenses it.

## Metrics to scale

At each semantic-diversity tier record separately:

- source documents
- unique sentence/paragraph structures
- index terms/entities/relations
- postings per term
- retrieved candidate count
- evidence nodes touched
- top-1 and top-k retrieval recall
- QA exact match / token F1 where meaningful
- abstention precision/recall
- ambiguity/conflict rate
- build throughput
- index memory
- query latency
- question physical activity
- answer physical activity
- schedule distribution
- replay identity

## Commands

Run unit/invariant tests:

```bash
pytest -q
```

Run the current benchmark:

```bash
python -m caslo_lm.cli qa-bench \
  --manifest data/qa_available_manifest.json \
  --out results/qa/available_data_qa.json
```

Ask one question:

```bash
python -m caslo_lm.cli qa \
  --manifest data/qa_available_manifest.json \
  --question 'How many hierarchy nodes were used in the 67 million token run?'
```

Interactive shell:

```bash
python scripts/qa_shell.py --manifest data/qa_available_manifest.json
```

Fetch more Viewer sampling shards on a connected runtime:

```bash
python scripts/fetch_fineweb_viewer_shards.py \
  --blocks '0:100,100000:100,1000000:100,10000000:100'
```

## Current unresolved proposition

The present 17/17 benchmark demonstrates that the indexed CASLO memory can be interrogated and can abstain with an inspectable evidence path. It does **not** establish general FineWeb QA quality.

The next unresolved proposition is:

> As genuinely diverse FineWeb sentence/paragraph structures grow by orders of magnitude, can CASLO preserve bounded inspectable retrieval, high evidence recall, correct abstention, and deterministic evidence-grounded answer resolution without retrieval explosion?
