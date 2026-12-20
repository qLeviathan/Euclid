# CASLO Monolithic Runtime

## One control plane

`caslo.py` is the single day-to-day control file.  It wires the already-proven CASLO
primitives without introducing another semantic implementation.

```bash
python caslo.py ingest --config configs/monolith.json
python caslo.py build  --config configs/monolith.json
python caslo.py inspect --model models/caslo_default
python caslo.py ask --model models/caslo_default --question "..."
python caslo.py math --model models/caslo_default --all
python caslo.py generate --model models/caslo_default --prompt "..."
python caslo.py bench --model models/caslo_default --prewarm metadata
python caslo.py serve --model models/caslo_default --transport unix
python caslo.py fpga-plan --config configs/monolith.json
```

Every build parameter can be overridden without editing code:

```bash
python caslo.py build \
  --set tokenizer.method=byte \
  --set context.max_context_tokens=1048576 \
  --set context.live_order=8 \
  --set reasoning.max_proof_depth=128 \
  --set reasoning.max_math_steps=8192 \
  --set reasoning.math_transition_mode=zeck_chunk \
  --set generation.top_k=32 \
  --set generation.fabric_width=64
```

## Corpus sources

FineWeb remains the default fixture, but ingestion is now source-agnostic.  Every source is
normalized to `CorpusRecord` before tokenization.

Supported adapters:

- existing CASLO JSON manifest;
- JSON arrays;
- JSONL / JSONL.gz;
- one text/Markdown file;
- recursive text/Markdown directory;
- inline records for tests;
- optional generic Hugging Face streaming dataset adapter (`datasets` package).

A build may concatenate any number of these sources.  See
`configs/mixed_corpus.example.json`.

The internal contract is deliberately not FineWeb-specific:

```text
arbitrary sources
    -> CorpusRecord[]
    -> deterministic tokenizer
    -> DOCSEP token tape
    -> exact bidirectional corpus pack F
    -> hierarchy H
    -> typed relations R
    -> provenance P
```

## Tokenization

The controller currently admits two exact deterministic tokenizers:

- `lexical` (default): reversible whitespace/word/punctuation pieces;
- `byte`: exact UTF-8 byte stream, fixed 256-symbol vocabulary.

Tokenization is a model-build choice and is written into the sealed bundle.  The corpus pack
reloads the same tokenizer automatically.

## Context controls

`context.max_context_tokens` is the admitted runtime/context policy bound.
`context.live_order` controls the finite prompt-local live graph / exact FM backoff depth.
Hierarchy block/fanout values remain separate coordinates.  Increasing context length does
not resize the W-bit physical fabric; the long-term corpus and structural graph are external
addressable memory.

## Recursive math reasoning

`data/multistep_math_programs.json` now contains eight evidence-grounded multi-step programs.
A program has:

```text
typed quantity leaves
      -> compact evidence proof DAG
      -> integer operation DAG
      -> canonical intermediate bit state after every operation
      -> constructed answer
      -> optional token-by-token physical answer realization
```

Admitted operations today:

- add;
- absolute difference;
- multiply by repeated CASLO addition;
- sum fold;
- compare;
- min/max.

Addition is decomposed into Fibonacci components.  Difference has two realization modes:

- `unit`: explanatory repeated F2 walk;
- `zeck_chunk`: inject the active Zeckendorf components of the difference.

Both must reach the same canonical semantic landing.  On the current eight-program suite,
8/8 unit/chunk pairs agree exactly.  The deepest controls demonstrate why the chunk mode is
needed for efficient hardware: 140 -> 8 and 110 -> 13 recursive state transitions while
preserving the same result.

## Sealed model format

`python caslo.py build` creates:

```text
models/<name>/
  model.json
  config.resolved.json
  reasoning_programs.json
  corpus_pack/
    tape.npy
    doc_starts.npy
    doc_ends.npy
    forward_sa.npy
    reverse_sa.npy
    forward_bwt.npy
    reverse_bwt.npy
    *_rank_offsets.npy
    *_rank_positions.npy
    tokenizer.json
    vocab.json
    manifest.json
  relations/
    strings.json
    subject.npy
    predicate.npy
    object.npy
    ...
    subject_order.npy
    predicate_order.npy
    object_order.npy
    manifest.json
```

The large arrays are uncompressed `.npy` by design so they can be memory-mapped.  The saved
FM rank postings allow startup without reconstructing the BWT/rank structure.  Typed
relations are also compiled once; source-specific extraction rules do not run at request
time.

Source prose is **not** duplicated into the corpus pack.  Full source shards remain the
provenance authority.

## Minimum response latency

The intended deployment is a persistent process:

```bash
python caslo.py serve --model models/caslo_default --transport unix \
  --socket /tmp/caslo.sock --no-source-records
```

Then request over the local socket:

```bash
python caslo.py request --transport unix --socket /tmp/caslo.sock \
  --json '{"op":"math","program_id":"summit_experiment_gap_doubled"}'
```

Do **not** start Python, deserialize the model, or rebuild an index per prompt.

The server separates answer planning from expensive evidence-grade physical trace capture.
A low-latency request returns the evidence/proof/answer plan immediately.  The generation or
FPGA path then realizes answer tokens recursively.  Full trace physicalization remains an
explicit audit mode, not a prerequisite for time-to-first-token.

Current tiny-fixture measurements (not full-FineWeb predictions):

- sealed bundle metadata-prewarm load: about 8.5 ms in the measured run;
- warm typed proof decision: about 1.75 ms mean over 20 requests;
- eight fast recursive-math plans: roughly 1.25-5.6 ms each in that run.

The latency theorem to preserve at scale is architectural: **no rebuild on the request
path**.
