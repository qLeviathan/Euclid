# CASLO Natural Long-Context Culmination Report

## Result

The integrated natural-text hierarchy test passed at **1,000,699**, **8,000,929**, **32,000,115**, and **64,009,978** lexical context tokens.

The Alice source passage was observed **once at token 0** and deliberately excluded from the local n-gram control memory. The intervening context consisted of real CASLO technical prose from the construction specification, derivation, reports, system prompt, architecture documents, and source notes. Those filler documents were repeated only to increase distance; the Alice passage itself was not repeated.

At the end of the 64M run the query was:

> Alice was beginning to get very tired of sitting by her sister on the bank, 

The automatically built document → paragraph → sentence hierarchy recovered paragraph node **2** (Zeckendorf address **100**) from source token 0. The model then generated **80 lexical tokens** through the ordinary candidate/schedule/commit path:

> and of having nothing to do: once or twice she had peeped into the book her sister was reading, but it had no pictures or conversations in it, and what is the use of a book, thought Alice,

The 80 tokens exactly matched the source continuation. The final Fibbinary state also matched independent additive replay.

## Scale

| Run | Context tokens | Hierarchy nodes | Paragraph nodes | Sentence nodes | Prime tok/s | Evidence generation tok/s | Peak RSS MiB | Exact continuation | Physical replay |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| 1M | 1,000,699 | 72,902 | 27,590 | 44,981 | 5,546,437 | 37.7 | 162.3 | True | True |
| 8M | 8,000,929 | 583,012 | 220,648 | 359,726 | 3,465,466 | 38.3 | 391.8 | True | True |
| 32M | 32,000,115 | 2,331,843 | 882,548 | 1,438,741 | 3,043,833 | 38.2 | 1,185.3 | True | True |
| 64M | 64,009,978 | 4,664,212 | 1,765,264 | 2,877,836 | 3,178,387 | 36.8 | 2,243.1 | True | True |


The largest run therefore preserved exact long-range continuation across **64,009,978 intervening lexical tokens** while retaining an explicit hierarchy of **4,664,212** span nodes. Context ingestion remains linear in stream size; retrieval for this experiment is an indexed exact ordered-anchor lookup rather than a scan across the context.

## First generated token: measured 64M example

Hierarchy provenance:

```text
paragraph node 2, Zeck address 100, tokens 0–120
        ↓ parent
 document node 1, Zeck address 10, tokens 0–238
        ↓
source text observed once at context start
```

At the first generated step the source distance was **64,010,009 lexical tokens**.

| Candidate | Source | Structural depth | Support | Best schedule | Activity proxy | Cycles | Rules | Touched |
|---|---|---:|---:|---|---:|---:|---:|---:|
| `and` | hierarchy | 31 | 38 | low_to_high | 22 | 4 | 4 | 8 |
| `not` | local | 2 | 15 | simultaneous | 29 | 2 | 5 | 13 |
| ``` | local | 2 | 10 | high_to_low | 44 | 8 | 8 | 15 |


The resolver selected **`and`** because the hierarchy supplied structural depth **31**, versus depth 2 for the local controls. In this particular physical state it also had the lowest activity proxy of the three candidates. Its Zeckendorf token address was **101000** and its selected physical schedule was **low_to_high**.

The selected candidate's schedule outcomes all landed on the same canonical state:

- `simultaneous`: activity 25, cycles 5, rules 5, touched 8; same final state = True
- `low_to_high`: activity 22, cycles 4, rules 4, touched 8; same final state = True
- `high_to_low`: activity 25, cycles 5, rules 5, touched 8; same final state = True


This is the semantic/physical separation in a single measured language event: one continuation identity, multiple legal physical realization paths, invariant canonical landing.

## What this proves

1. Real text is deterministically segmented into exact lexical tokens and document/paragraph/sentence objects.
2. An ordered natural-text span observed once at the start can be recovered after tens of millions of intervening lexical tokens without scanning those intervening tokens.
3. The distant hierarchy can introduce the winning continuation even when the source passage is absent from the local n-gram control memory.
4. The retrieved continuation drives recursive generation; every emitted token still passes through CASLO candidate interaction, schedule comparison, resolution, canonical physical commit, and trace emission.
5. The 64M run generated 80 exact source tokens and ended in the independently expected Fibbinary landing.
6. The State Cascade can visualize the actual competing candidate traces rather than a schematic approximation.

## What this does **not** prove

- This is **not held-out FineWeb language quality**. No FineWeb shard is mounted in this runtime.
- The filler corpus is real prose but repeated to create distance; it is not 64 million unique lexical tokens.
- Retrieval uses an **exact ordered lexical anchor**. General semantic/paraphrase retrieval is still unresolved.
- Exact continuation is retrieval-backed continuation, not evidence that CASLO has learned open-ended language semantics from 64M unique text.
- The activity score is a logical work/switching proxy, not measured joules.
- RTL/physical FPGA parity still requires an HDL simulator and then an attached board capture.

## Reproduce

```bash
export PYTHONPATH=src:.
python -m caslo_lm.cli natural-demo --target-tokens 1000000 --max-new 80
python -m caslo_lm.cli natural-demo --target-tokens 8000000 --max-new 80 --out results/natural_long_context_demo_8m.json
python -m caslo_lm.cli natural-demo --target-tokens 32000000 --max-new 80 --out results/natural_long_context_demo_32m.json
python -m caslo_lm.cli natural-demo --target-tokens 64000000 --max-new 80 --out results/natural_long_context_demo_64m.json
python experiments/render_natural_cascade.py results/natural_long_context_demo_64m.json --svg docs/CASLO_STATE_CASCADE_64M.svg --html artifacts/CASLO_NATURAL_64M_DEMO.html
pytest -q
```

See `docs/STATEFLOW_COMPLETE.md`, `docs/CASLO_COMPLETE_STATEFLOW_VERTICAL.svg`, and `artifacts/CASLO_NATURAL_64M_DEMO.html` for the complete data/function flow and measured example.
