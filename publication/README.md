# Euclid · Four-board parity study

**Marc Castillo · 20 December 2026**

Four physical FPGAs produced the same results on a fixed set of 260 test cases. Each result also matched the software reference. Across all four boards, **1,040 of 1,040 comparisons passed**.

| Board | Hardware | Canonicalization | Ordered append | Candidate selection | Mismatches |
|---|---|---:|---:|---:|---:|
| A | Colorlight i9 · ECP5 | 120/120 | 60/60 | 80/80 | 0 |
| B | Colorlight i9 · ECP5 | 120/120 | 60/60 | 80/80 | 0 |
| C | Colorlight i9 · ECP5 | 120/120 | 60/60 | 80/80 | 0 |
| D | UPduino v3.1 · iCE40 UltraPlus | 120/120 | 60/60 | 80/80 | 0 |

## What the experiment tested

Can two FPGA families reproduce the same bounded operations on identical inputs? A host sent each board the same inputs in the same order, one board at a time. It checked each response against the expected result and compared corresponding outputs across all four boards.

The experiment used **257 distinct inputs** across 260 cases. Three canonicalization inputs appeared twice each. Repeating the suite on four boards gives 1,040 comparisons. The [data table](results.csv) lists the counts by board and operation so readers can recompute the totals.

## Limits

The first clock target for board D failed the design tool’s timing check. The physical test used a lower clock setting that passed. All results concern output agreement. The study does not measure speedup, energy efficiency, performance on unseen language data or execution of a complete language model.

This summary reports the author’s measurements. This repository contains aggregate results only. It omits source code, test inputs and individual device responses, so the physical run cannot be independently reproduced from this repository alone.

## Citation and rights

Marc Castillo (2026). *Euclid — Four-board parity study*. Research report, 20 December 2026.

See [Rights and permissions](NOTICE.txt).
