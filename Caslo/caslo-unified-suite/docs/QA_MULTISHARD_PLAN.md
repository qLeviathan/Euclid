# FineWeb Multi-Shard QA Scaling Plan

## Two meanings of "shard"

Keep these distinct in reports:

1. **Viewer sampling shard** — a reproducible offset slice obtained from Hugging Face Dataset Viewer. Useful in this runtime and for fast diversity tests.
2. **Physical FineWeb parquet shard** — a large converted dataset file. This is the correct unit for corpus-scale ingestion on a connected machine with parquet support.

Never call Viewer slices physical FineWeb parquet shards.

## Immediate viewer ladder

The included fetcher accepts blocks such as:

```bash
python scripts/fetch_fineweb_viewer_shards.py \
  --blocks '0:100,100000:100,1000000:100,10000000:100,100000000:100,1000000000:100'
```

Each block becomes an independent JSON shard and a generated manifest.

The goal is not context distance now; it is **semantic diversity**. Track:

- unique documents
- unique paragraphs/sentences
- unique normalized terms/entities
- semantic index records
- postings per term
- candidates/query
- evidence nodes touched/query
- top-1/top-k retrieval accuracy
- QA exact/F1
- abstention accuracy
- build throughput
- index memory
- query latency

## Physical parquet ladder

On Favel/Cowork or another connected machine:

```text
FineWeb parquet shard(s)
    -> streaming row reader
    -> deterministic lexical tokenizer
    -> document/paragraph/sentence preparation
    -> CASLO hierarchy provenance
    -> deduplicated semantic records
    -> persistent inverted index
    -> QA/generation
```

Start with 1, then 4, then 16, then 64 parquet shards. Do not increase context duplication to fake diversity.

## Question progression

### Tier A: direct fact

- Who ...?
- When ...?
- Where ...?
- How many ...?
- Which ...?

### Tier B: paraphrased fact

Question wording does not appear in source.

### Tier C: repeated-entity disambiguation

Same entity/name appears in multiple documents with different facts.

### Tier D: two-evidence composition

Answer requires facts from two retrieved source structures.

### Tier E: conflict/uncertainty

Two sources disagree. CASLO must preserve both evidence paths and refuse false certainty.

### Tier F: free answer generation

Generate prose only after retrieved evidence has been resolved; every answer clause retains provenance.

## Acceptance gate for each scale

Do not advance merely because ingestion completes. Require:

- no source/provenance collisions in tested set
- exact replay
- unsupported controls abstain
- retrieval recall does not collapse
- candidate set remains bounded enough to inspect
- memory/query growth is measured rather than inferred
