# CASLO corpus-pack interchange contract

The full FineWeb stream compiler and every downstream memory compiler share one token-coordinate authority. No downstream stage re-tokenizes source text.

## `tokens.u16`

Little-endian `uint16` token IDs. `65535` is reserved as `DOCSEP` and must never be emitted by the language tokenizer.

```text
[doc 0 tokens][65535][doc 1 tokens][65535] ...
```

GPT-2's 50,257-token vocabulary fits. If a future vocabulary reaches the reserved value, the token store widens to u32; arithmetic semantics do not change.

## `documents.jsonl`

One row per document, ordered by tape position:

```json
{
  "document_index": 0,
  "record_id": "...",
  "shard_id": "...",
  "source_file": "...parquet",
  "row_group": 0,
  "row_index": 17,
  "token_start": 0,
  "token_end": 412,
  "url": "...",
  "date": "...",
  "dump": "CC-MAIN-..."
}
```

`token_start` is inclusive and `token_end` is exclusive. `tokens[token_end]` must be `DOCSEP`; the next document begins at `token_end+1`.

The sidecar contains locators/metadata only, never source text.

## Gate

Run:

```bash
python scripts/validate_docsep_tape.py \
  --tape tokens.u16 \
  --documents documents.jsonl \
  --out results/docsep_validation.json
```

Acceptance:

- every sidecar span is ordered and non-overlapping;
- every `token_end` points at `DOCSEP`;
- no `DOCSEP` appears inside a document span;
- next start equals prior end + 1;
- final sidecar row accounts for the complete tape;
- all source identifiers/locations required for provenance are present upstream.

## Downstream compilers

The following layers consume token coordinates from this contract:

```text
tokens.u16 + documents.jsonl
   |
   +-- exact forward/reverse FM or r-index
   +-- sampled locate/extract sidecar
   +-- sentence/paragraph/document hierarchy
   +-- typed relation evidence postings
   +-- frozen M-2 trace replay
```

The deploy pack may later retire the explicit tape if the compressed bidirectional text index plus source extraction samples is measured smaller/faster. The stream contract remains the construction authority either way.
