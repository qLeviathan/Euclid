# Euclid reproduction guide

> **Private replication materials.** The complete package contains implementation details. Only the separate results summary is a candidate for public distribution.

**Research snapshot · 20 December 2026 · Marc Castillo**

The first experiment asks whether four physical FPGAs reproduce the same ordered operations as the Python reference. They agreed on 260 cases with 257 distinct inputs. Replaying the observations requires only Python. Running new hardware trials requires the boards and toolchains in the [hardware protocol](hardware/README.md).

## 1. Start offline

Extract the ZIP and change to the folder containing this file. Use CPython 3.11.

```sh
python -B -S reproduce.py
```

The script checks the archive manifest when present, folds and unfolds a UTF-8 example, tests a low-shell collision and compares the binary requests and replies to regenerated expectations. The four-board result must print `260 identical result payloads`. The separate HC test must print `2200 transactions match`. The last line must be `PASS`. This opens no serial ports.

## 2. Reproduce the software results

Use a fresh virtual environment. On Windows PowerShell run the following.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-release.txt
.\.venv\Scripts\python.exe -B reproduce.py --full
```

On Linux or macOS use the corresponding Python executable.

```sh
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements-release.txt
.venv/bin/python -B reproduce.py --full
```

The reference environment was Windows x64, CPython 3.11.9, NumPy 2.2.6, pytest 8.3.4 and tiktoken 0.13.0. Installation and a first GPT-2 vocabulary lookup may require internet access. The ledger check requires the GPT-2 encoding and fails on a byte fallback. The two fixture generators run in a temporary directory. They must reproduce the full vector file and both self-test ROMs with the same text after newline normalization.

## 3. Read the evidence

| Experiment | Observed result | Scope |
|---|---|---|
| E01 · Reconstruction | 27 UTF-8 bytes round-tripped through 270 bits. All 1,364 sequences of lengths 1–5 over four token IDs had distinct folds. | Finite codec checks. This example expands the input. |
| E02–E04 · Memory and retrieval | Ordered permutations differ, interned states can be reused, and a repeated-span fixture finds offsets 0, 1 and 3. | Sentence-local exact retrieval. No corpus-scale precision or recall estimate. |
| E05 · Continuation | Deterministic toy continuation and trace replay passed. The archived chain validated over 378 records with 30/30 matching token deposits and exact decoded JSON agreement. | Reconstructs a stored output, including its repetition. No new training or evaluation on unseen documents. |
| E08 · Arithmetic | 3,003 multisets of 0–6 deposits across shells 2–9 matched greedy encoding and were idempotent after normalization. | Repeated deposits and low-shell boundary identities are included. |
| E09 · Hardware | All 1,040 measured transactions passed on the four boards. A separate 2,200-case HC test passed before and after restoration. | Three bounded operations and a separate composition design. |
| E10 · Controls | An unordered value representation collides on length-three permutations. Splitting a document midstream changes memory. | Small counterexamples. No architectural performance ranking. |

The complete core suite passed **87 tests**. Inspect [test_fold.py](Anthropic/euclid/tests/test_fold.py), [test_spine.py](Anthropic/euclid/tests/test_spine.py), [test_memory.py](Anthropic/euclid/tests/test_memory.py), [test_generation.py](Anthropic/euclid/tests/test_generation.py) and [test_fabric.py](Anthropic/euclid/tests/test_fabric.py) for the predicates behind the table. E06 held-out prediction and E07 scaling require separate studies. No power, general language quality or whole-model FPGA residency result is included.

### What changed

The [settler](Anthropic/euclid/structure/fabric.py) uses the existing local rewrite engine. It splits the lowest duplicate first, then carries the highest adjacent pair when no duplicate remains. At shell 2, two units become one shell 3. At shell 3, two units become shells 2 and 4. Firing counts belong to that schedule. The greedy encoder is an independent value check.

An occurrence regression exposed an unconditional stop after the first match in each sentence. Both lookup routes now return overlapping matches. Explicit early stopping still returns just the first. No match crosses a sentence or document boundary. Empty queries raise an error.

### Provenance and distribution

The source base was `1143b610c778027bbe31eeaaef5d0e9a69847ee4` plus the documented working-tree changes. The private archive's `SHA256SUMS` identifies its actual contents. These integrity checks do not authenticate the publisher. The sample ledger retains the original compact audit reader. The package excludes external corpora, precompiled programs, bitstreams, USB serial numbers, private flash backups and unrelated research forks. Directory labels preserve source layout and imply no endorsement.

To regenerate the source archive run `python -B make_release.py --private`. The explicit file list, normalized line endings and fixed ZIP timestamps keep packaging deterministic on the tested toolchain. A separate SHA-256 file accompanies the archive. Citation metadata is in [CITATION.cff](CITATION.cff). No distribution license has been selected.
