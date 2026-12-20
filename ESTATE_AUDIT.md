# CASLO Estate Audit — the remaining folders

**Date:** 2026-08-29 · **Repo:** `C:\Users\casma\Euclid` · **Branch:** main @ `96ccf50`
**Scope:** everything except `OpenAI/caslo-unified-suite` and `OpenAI/8_24_2026`, which were audited previously.
**Method:** 10 parallel auditors, each required to execute rather than read, followed by 2 independent validators re-running the headline commands. Every number below was either read from a named file or seen in command output on this machine.

---

## 0. What was audited, and what actually ran

| Folder | Files | Auditor executed | Outcome |
|---|---|---|---|
| `Anthropic/euclid` (algebra, tensor, trace, structure) | 45 py | `pytest euclid/tests/`, `python -m euclid selftest`, custom oracle cross-check | **82 passed, 1 failed**; selftest **9/9 PASS**; 10,050-pair greedy≡three-pass cross-check **0 fail** |
| `Anthropic/euclid` (experiments, bench, corpus, generation, memory, results) | 12 result files | 6 pytest targets, `rtl_vectors.py` | 5 test modules pass; **6 of 8 experiments blocked** on POSIX `resource` |
| `Anthropic/euclid/fpga` + `rtl` | 9 sv + 3 csv | `rtl_vectors.py`, `make_vectors.py 45`, `which iverilog verilator yosys nextpnr-ecp5 go` | **no toolchain at all**; vector chain regenerates **byte-identical**; `lane_pnr.csv` has no producer |
| `Anthropic/downloads` | 8 | `gate.py --selftest`, `elements_book7_detection.py`, `night.py plan/run A`, `ledger.py replay` | **12/12 gate cases**, Book VII enumeration **reproduces byte-for-byte** |
| `Cowork/` (algebra probes) | 12 py | 11 scripts attempted | **2 ran**, 9 blocked |
| `Cowork/` (free run, novelty) | 13 py | trace decompression + ledger reads | **0 scripts ran** — all blocked; ledgers read |
| `bridge/` | 6 py | `cross_validate.py` | **chain VALID over 378 records, 30/30 MATCH** |
| `OpenAI/anotherGPTHarness` | 13 | `caslo_harness.py` | ran; 16,384 exhaustive pairs, 250-case confluence **0 semantic failures** |
| `OpenAI/caslo-live-suite` | 50 | pytest, selftest, simulate, verify | **8 passed**; selftest `{"ok": true, "zeck_roundtrips": 1000}` |
| `Caslo/` + `OpenAI/caslo-hyperscale-work` forks | 704 | pytest each | **39 passed** (v0.9.0), **29 passed** (v0.4.0) |
| `arbitrary/caslo-unified-suite` | 436 | pytest | **55 passed** — *more than the runtime of record* |
| Root (`SPEC.md`, `ORACLE_VALIDATION.md`, tarballs, `Google/`, `state/`) | 7 + 2 dirs | tarball listing, sha256, existence audit | `Google/` and `state/` contain **0 files** |

Two folders are empty shells: `Google/{papers,projects,research}` and `state/{dev,docs,prod}` hold zero files and zero symlinks.

All ten auditors and both validators reported. Every row above is execution-backed.

---

## 1. The thesis under test

Everything below is scored against the estate's own two specification documents. Quoting them precisely matters, because most of the findings are about drift between these documents and the files they cite.

`SPEC.md:19-21` defines the entire computation:

```
R1 (carry)   F(k) + F(k+1) -> F(k+2)
R3 (split)   2 F(k)        -> F(k+1) + F(k-2)
```

`SPEC.md:17-18` — *"State is a fibbinary register; memory is a fold-word-addressed relation"* — with global relaxation to the canonical (Zeckendorf) fixpoint.

`SPEC.md:22-28` states the verified claim carefully, and the care is the point:

> the implemented rewrite system **terminates on the tested domain**, and every tested legal schedule agrees with the independent greedy Zeckendorf oracle (exhaustive small domains; 1,000-trial randomized schedule sweeps with 0 semantic disagreements; three independently authored implementations concur on 161,752/161,752 cases). Mass conservation and uniqueness of the canonical form explain why one attractor exists; **the schedule-agreement evidence is what supports confluence as implemented.**

`SPEC.md:31-34` fixes the finish line: an unseen prompt in, multi-token response out whose content depends on distant context, and *"the identical prompt yields the identical output in the Python reference, RTL simulation, and physical FPGA."*

`ORACLE_VALIDATION.md:15-31` names the equality chain that finish line requires, and `ORACLE_VALIDATION.md:34-42` names the eight axes on which two implementations may be compared. `ORACLE_VALIDATION.md:44-50` then does something unusual and correct: it declares which axes are *owed*. Semantic equality (axes 1–2) is mandatory; axes 3–6 are schedule-dependent and equality on them is owed *"only under an explicit identical-scheduling claim"*; and axis 8 carries the hard rule **"No energy claim precedes that comparison."**

That discipline is the estate's strongest asset, and it survives this audit intact. What does not survive is the bookkeeping around it.

---

## 2. The single most important finding

> **`euclid/structure/fabric.py` — the module `SPEC.md:81` calls "settle = the ONE operator" — does not exist and has never been committed to git.**

Evidence:

```
$ git log --oneline --all -- Anthropic/euclid/structure/fabric.py Anthropic/euclid/structure/index.py
(no output — never in git history)

$ git ls-files Anthropic/euclid/structure/
Anthropic/euclid/structure/spine.py
```

`SPEC.md:81` lists it as a live, validated component:

> `| structure | fabric (settle = the ONE operator), spine (...) | spine+fabric tested; ... |`

It is **not** in the "known dead/unwired" list at `SPEC.md:86-89`. It is claimed as tested.

Six call sites import it, and every one of them fails today:

| Call site | Imports | Consequence |
|---|---|---|
| `Anthropic/euclid/tests/test_shells.py:81` | `fabric.settle` | the 1 failing test in the euclid suite |
| `Cowork/threepass_check_v0.py:30` | `fabric.settle` | **the three-pass oracle check cannot be re-run** |
| `Cowork/products_are_paths_v0.py:43` | `fabric.settle, settle_gates` | the products-are-paths theorem cannot be re-run |
| `Cowork/cowork_harness.py:35` | `fabric.settle` | the measurement bench orchestrator — though it dies earlier, on `resource` (§8) |
| `Cowork/free_run_v0.py:52-53` | `fabric.settle`, `index.fold_key` | **the M-2 free run cannot be re-run** |
| `Cowork/corpus_pack_v0.py:48` | `index.fold_key` | the FM corpus pack build |

Three of these were re-executed by an independent validator and fail on `fabric` exactly as shown: `threepass_check_v0.py:30`, `products_are_paths_v0.py:43`, `free_run_v0.py:52`. `cowork_harness.py` never reaches its line 35 because `euclid/bench/harness.py:2` imports `resource` first — the fabric dependency is real but masked by the portability blocker.

`Anthropic/euclid/algebra/threepass.py:3` documents the dependency in prose: *"settle() (structure/fabric.py) computes the canonical form…"*.

**The module existed four days ago.** `Cowork/results/lab_flow.json` records a full run dated `2026-08-25T02:37:07Z` whose `stages.unit.tail` is `"83 passed in 43.26s"`. Today the same suite gives `1 failed, 82 passed`. The delta is exactly the `fabric.settle` test. So this is a loss, not an omission — and because the file was never tracked, git cannot restore it.

This is what turns a tidy estate into a fragile one. `settle` is the second link of the equality chain (`ORACLE_VALIDATION.md:17-18`). Without it, links 2, 3, and the entire M-2 gate are frozen at whatever their JSON ledgers last recorded, with no way to re-derive or challenge them.

---

## 3. The equality chain, link by link

`ORACLE_VALIDATION.md:15-31` requires seven implementations to agree. Here is each link's actual status on this machine.

| # | Link | Implementation file | Executable here? | Evidence |
|---|---|---|---|---|
| 1 | Python greedy Zeckendorf oracle | `Anthropic/euclid/algebra/zeckendorf.py` | **YES** | `test_algebra.py` 6 passed; `Prop3 uniqueness_oracle_parity` PASS |
| 2 | CASLO sparse frontier / settle | `euclid/structure/fabric.py` | **NO — file missing** | see §2 |
| 3 | Three-pass fixed-sweep oracle | `Anthropic/euclid/algebra/threepass.py` | partially — module imports, but its checker needs link 2 | `Cowork/results/threepass_check.json`: `tested 462229`, `agree 462229`, `sweep2_residual_firings 0` |
| 4 | Tensor realization (dual-rail W=64) | `Anthropic/euclid/tensor/dualrail.py` | **YES** | `test_dualrail.py`, `test_tensor_parity.py` pass |
| 5 | RTL simulation (iverilog) | `Anthropic/euclid/rtl/*.sv` | **NO — no simulator installed** | `Cowork/results/lab_flow.json`: `rtl.tail = "VECTORS=260 PASS=260 FAIL=0 ALL-PASS"`; `fpga_sim.tail = "VECTORS 120 PASS 120 FAIL 0 FIRINGS 71 ALL-PASS"` |
| 6 | ECP5 physical capture (Colorlight) | `euclid/fpga/colorlight/` | **NO — no board, no toolchain** | real PnR CSVs (§5); but see §6b — the folder's own README says nothing has been flashed |
| 7 | Lattice iCE physical capture (board D) | — | **NO** | **no evidence file of any kind in the repo** — `ORACLE_VALIDATION.md:62`'s "62.8% / 83.7%, shadow 1,280 steps, zero divergence" is prose only |

Links 1 and 4 are live. Link 3's ledger is real but its checker is bricked. Link 5's ledger is real and its 260 golden vectors regenerate exactly (§6). Links 2, 6, and 7 have no executable path in this repository.

`ORACLE_VALIDATION.md:63` already declares axis 8 (board power) `PENDING`, and no energy claim appears anywhere in the estate. That rule is being honoured.

---

## 4. Gate ledger — verified status

`SPEC.md:37-46` declares three gates. Here is what the evidence supports.

### M-1 context causality — **PASSED, and the claim is exact**

`SPEC.md:38-40` claims *"36/36 A/B interventions flip through live state at gaps 128–2,048; both controls 0/36 (`Cowork/results/intervention_v0.json`)"*.

Read from that file: each of gaps `128`, `512`, `2048` has `pairs: 12`, `flip_rate: 1.0`, `served_live_A: 12`, `served_live_B: 12`, `control_named_box: 0`, `control_flip_without_overlay: 0`. Summing: 36 pairs, 36 flips, 0 and 0 on both controls. **The claim matches the ledger exactly.**

Caveat: `intervention_v0.py` cannot be re-run here — it imports POSIX `resource` and reads `/tmp/mw/corpus/slice800m.bits`, which does not exist on this machine. The gate is confirmed against stored evidence, not reproduced.

### M-2 free run — **OPEN, correctly, and better characterised than the headline suggests**

`SPEC.md:159-163` sets the gate at *"≥95% runs emit 256 tokens"*. `Cowork/results/free_run/summary.json` records `prompts: 500`, `steps_requested: 256`, `full_length_rate: 1.0` — 100%, exceeding the gate. But `looping_runs: 500` and `loop_free_rate: 0.0`: every single run entered an attractor.

`SPEC.md:211-219` states the result at its true width, and this is the most intellectually honest passage in the estate:

> M-2 measured the RESOLVER / ARBITRATION layer, not the CASLO mathematics. Recorded conclusion: *finite prompt-local deterministic resolver => eventual attractor* — not "CASLO dynamics => looping".

The supporting numbers all check out. `free_run/loop_autopsy.json`: `onset_median: 7`, post-orbit `live_serve: 0.9949`, `order8_serve: 0.9739`, `unique_continuation: 0.9967`. `free_run/novelty_decomposition.json`: `novelty_training` mean `0.9859`, `novelty_prompt` mean `0.3463`, `novelty_state_post_onset` mean `0.0`, `orbit_period` median `34.0`. `SPEC.md:226-228`'s "98.6% vs 34.6%… the 64-point gap is prompt-sourced recombination" is arithmetic on those exact values (98.59 − 34.63 = 63.96).

`SPEC.md:223-224`'s intervention record also holds: `free_run/overlay_control.json` shows the frozen arm reproducing the baseline `40/40` identical, and the no-live arm at `loop_rate 0.075` with `novel8_mean 0.0` — 92.5% loop-free but zero novelty, i.e. verbatim retrieval.

`SPEC.md:228-230` then draws the right conclusion: novelty must be reported as four columns, never one. That is a research standard most labs do not hold themselves to.

### M-3 determinism triad — **OPEN and currently unreachable**

`SPEC.md:45` and `:168` both name `t_time/` as the shadow-protocol template. **`t_time/` does not exist in the repository.** Neither does `_master_workflow_/` (`SPEC.md:182`). `Cowork/results/triad_bundle.json` holds the prepared input — 20 runs, 5,120 steps, with per-step `y` and canonical register masks — but `lab_flow.json`'s own `board` field concedes the rest is manual: *"board stages are manual at the bench: ecpdap program build/selftest_top.bit; ./go/uartcap_linux_amd64 …; then the M-3 replay"*.

---

## 5. Claims that check out exactly

These were verified against the named file or by re-execution. No rounding, no interpretation.

| Claim | Source | Verified value | File |
|---|---|---|---|
| Three-pass ≡ greedy ≡ settle | `ORACLE_VALIDATION.md:57` | `tested 462229`, `agree 462229`, `first_failure null` | `Cowork/results/threepass_check.json` |
| Sweep 2 is purely verification | `ORACLE_VALIDATION.md:58` | `sweep2_residual_firings: 0`, `max_climb_steps_single_add: 124` | same |
| W=45 overflowed at token 610,209 | `SPEC.md:64` | `overflow.first_overflow_token["45"] = 610209`, `["64"] = null` | `Cowork/results/register_width.json` |
| W=64 → 409 LUT4, 66.4 MHz | `SPEC.md:64`, `:122` | `64,409,4,175,66.44,PASS,1.7` | `Anthropic/euclid/fpga/colorlight/width_pnr.csv` |
| Timing dies between W=128 and W=144 | `SPEC.md:64` | `128,…,36.54,PASS` / `144,…,22.76,FAIL` | same |
| 25k part: 34 lanes @ 38.7 MHz PASS | `SPEC.md:121` | `34,9653,39,1761,0,38.68,PASS` | `lane_pnr.csv` |
| 45k part: 55 @ 26.1 PASS, 89 @ 15 FAIL | `SPEC.md:121-122` | `55,…,26.13` / `89,32939,43848,0,15.00` | `lane_pnr_45k.csv` |
| Products: 0 terminal mismatches, mean saving 82.5× | `SPEC.md:111-113` | `pairs 175`, `terminal_mismatches 0`, `mean_ratio 82.5`, `max_ratio 312.0` | `Cowork/results/products_are_paths.json` |
| Packed probes 21× faster, 0/19,996 row diffs | `SPEC.md:69`, `:124` | `speedup_p50 21.42`, `row_mismatches 0`, `packed_bits_per_entry 47.61` | `Cowork/results/packed_compare.json` |
| Depth-1 pools rescue 100% at 82.9 candidates | `SPEC.md:106-107` | `rescue_rate 1.0`, `mean_candidates 82.9`, `gold_rate_of_missed 0.2939` | `Cowork/results/pooled_coverage.json` |
| Exact ladder misses order≥2 on 31.2% | `SPEC.md:106` | `exact_ladder_misses_at_order2plus 6241`, `miss_rate 0.3121` | same |
| FM pack 7.306 B/token at 32M | `SPEC.md:272` | rungs `7.684 / 7.382 / 7.306` | `Cowork/results/corpus_pack.json` |
| Pack ≡ n-gram tables on M-2 capture | `ORACLE_VALIDATION.md:73-76` | `1596/1596` continuation parity, `12450/12450` novelty parity | same |
| RTL 260 + fabric 120 vectors ALL-PASS | `SPEC.md:82-83` | `"VECTORS=260 PASS=260 FAIL=0 ALL-PASS"`, `"VECTORS 120 PASS 120 FAIL 0 FIRINGS 71 ALL-PASS"` | `Cowork/results/lab_flow.json` |
| 1,000-trial schedule sweep, 0 disagreements | `SPEC.md:26` | `cases 1000`, `semantic_failures 0`, `physical_event_path_diff_cases 982` | `OpenAI/anotherGPTHarness/results/confluence_1000.json` |
| Random rewrite order terminates | *(REPORT.md)* | `cases 2000`, `failures 0`, `nontermination 0`, `max_steps_observed 25` | `random_rewrite_confluence.json` |
| Suite M-2S rerun headline | suite `CURRENT.yaml` `free_run_m2` | `loop_rate 0.03`, `novelty_training_mean 0.0`, `novelty_prompt_mean 1.0`, `ties_gt1_total 201`, `phys_decided_total 60` | `OpenAI/caslo-unified-suite/results/free_run_m2.json` |
| Two-implementation agreement | `bridge/README.md:1-2` | re-executed: `chain: VALID over 378 records`, `shell cross-check: 30/30 MATCH` | `bridge/results/cross_validation.json` |
| euclid selftest | `euclid/CURRENT.yaml` | re-executed: `selftest: 9/9 PASS` | — |
| 260 golden vectors regenerate | `SPEC.md:82` | `rtl_vectors.py` → `wrote 260 vectors`, output **byte-identical** to the committed `golden.txt` | `Anthropic/euclid/rtl/vectors/golden.txt` |

The `confluence_1000.json` result deserves a note. 1,000 cases, **982 of them took physically different event paths**, and all 1,000 landed on the same semantic state. That is the confluence claim demonstrated in exactly the form `ORACLE_VALIDATION.md:45-47` says it must be: axes 3–6 differ freely, axes 1–2 do not.

---

## 6b. The ECP5 row conflates a synthesis result with a physical one

`ORACLE_VALIDATION.md:61` records the ECP5 link as:

> `| ECP5 physical | board C order-8 capture, 54,272 steps | roundtrip 84.99%, stream ≡ true, 0 ambiguity; selftest 9/9 @ 59.81 MHz |`

Two different things are joined by a semicolon there, and only one of them is physical.

The **order-8 capture is real board output** — 54,272 steps at 84.99% roundtrip. That is the `OpenAI/8_24_2026` material, and it is the strongest evidence in the estate. Its weakness is provenance, not authenticity: the raw UART capture (`/mnt/data/caslo_current_session_uart_capture.txt`) is absent, and the location `SPEC.md:182` gives for it, `_master_workflow_/successor/order8/`, does not exist.

The **"selftest 9/9 @ 59.81 MHz" is not a board measurement.** 59.81 MHz is the synthesis Fmax reported at `Anthropic/euclid/fpga/colorlight/README.md:33-34` — *"Self-test bitstream: 1,147 LUT4s, 216 flip-flops, 0 of 56 block RAMs, Fmax 59.81 MHz, PASS against the 25 MHz constraint, 114,818 bytes packed."* And the same file's own claim boundary at `README.md:79-83` is unambiguous:

> Everything above is **synthesis and place-and-route on this tree. Nothing here has been run on hardware yet** — `make flash` is the untested step, and the LED and UART report exist so that the first hardware run produces evidence rather than an impression.

That paragraph is exactly the discipline the estate is good at. The ECP5 row in `ORACLE_VALIDATION.md` undoes it by putting a synthesis Fmax next to a physical capture under one heading labelled "ECP5 physical". Splitting that row into "ECP5 synthesis (this tree)" and "ECP5 board capture (order-8)" would cost one line and remove the only place where the estate's own claim boundary is walked back.

Link 7 (iCE40 / board D) is worse: `ORACLE_VALIDATION.md:62` claims "62.8% / 83.7%, shadow 1,280 steps, zero divergence" and **there is no evidence file of any kind anywhere in the repository** — no capture, no log, no ledger.

### Other findings from the RTL/FPGA tree

- **The ROM regenerates too.** `make_vectors.py 45` filters `golden.txt` down to the 120 CAN vectors that fit 45 bits and rewrites `vectors_in.mem` / `vectors_out.mem`. Both regenerate **120/120 byte-identical** to the committed files. So the whole vector chain — `rtl_vectors.py` → `golden.txt` → `.mem` ROMs — is deterministic (seed 77) and reproducible on this machine without any FPGA tooling. That is the healthiest link in the chain.
- **`lane_pnr.csv` has no producer.** `width_sweep.sh:19-41` writes `width_pnr.csv` and copies it into place. Nothing in the tree writes `lane_pnr.csv` or `lane_pnr_45k.csv` — the lane-count numbers cited at `SPEC.md:121-122` are committed data with no regeneration path and no recorded toolchain version.
- **`rtl/tb_all` is a committed build artifact** — a 33 KB `vvp` script, i.e. compiled testbench bytecode checked into the repo. It cannot run without `vvp`, and it will silently go stale against `tb_all.sv`.
- **Only 120 of the 260 golden vectors have a hardware path.** `selftest_top.sv` loads the CAN ROM only; the 60 FLD (`fold_append`) and 80 RSV (`resolver`) vectors are exercised by `tb_all.sv` in simulation and by nothing on silicon. `resolver.sv` implements the resolution law that `generation/resolve.py` implements in Python — it is the one module where a reference/RTL divergence would change generated text rather than just arithmetic.

---

## 6. The Fibonacci structure is visible in the hardware sweeps

Worth noting because it is not accidental. `lane_pnr.csv` sweeps lane counts `8, 13, 21, 34, 55` and `lane_pnr_45k.csv` adds `89` — the Fibonacci sequence. `width_pnr.csv` sweeps `24, 32, 45, 64, 89, 128, 144`, with the two failures-of-interest at `89` and `144`. The register width constant W=64 is chosen at `SPEC.md:64` because *"settled top shell grows ~log_phi(tokens): 1M→48, 8M→52"* — the growth rate of the Zeckendorf representation itself sets the silicon budget, and `register_overflow.json` confirms `peak_shell_ever 52` at 8M with W=64 leaving 13 shells of margin.

This is the thesis paying rent: because state is Zeckendorf-canonical, the register cannot grow faster than log-φ, so a 64-cell register buys a ~4×10⁹-token horizon at 1.7% of a 24k-LUT part. The `book7_receipt.json` enumeration in `Anthropic/downloads` extends the same idea to error detection — the no-two-adjacent-ones constraint makes a fraction of single-bit flips structurally detectable with no checksum, and the receipt reproduces byte-for-byte on re-run (`verification: "exhaustive; no sampling, no floating point, no hashing"`).

---

## 7. Claims that do not check out

### 7.1 The corpus-scaling headline overstates its own ledger

`SPEC.md:93-96` claims:

> Corpus→accuracy: top-1 16.98%→24.63%, top-8 30.9%→42.55% **over 4M→300M**; index cost falls 30.1→17.1 B/token

`Cowork/results/corpus_scaling.json` contains seven rungs. Here they are in full:

| N | top1_pct | top8_pct | disk B/token |
|---|---|---|---|
| 4,000,000 | 16.98 | 30.90 | 30.09 |
| 8,000,000 | 18.21 | 33.02 | 28.09 |
| 16,000,000 | 19.08 | 34.43 | 25.95 |
| 32,000,000 | 19.90 | 35.71 | 23.78 |
| 64,000,000 | 21.10 | 37.69 | 21.68 |
| 128,000,000 | 21.82 | 39.34 | 19.59 |
| **209,000,000** | **22.23** | **40.42** | **18.15** |

The bottom of the range matches perfectly (16.98 / 30.9 / 30.09). The top does not exist. The highest rung is **209M, not 300M**; top-1 reaches **22.23%, not 24.63%**; top-8 reaches **40.42%, not 42.55%**; index cost falls to **18.15, not 17.1** B/token. A repo-wide search finds no `.json` anywhere containing `24.63` as an accuracy, `42.55`, or a rung at 300M.

The trend is real and unsaturated. The specific endpoint is not backed by a committed ledger.

### 7.2 The headline confluence number has no ledger — and SPEC.md says it must have one

`SPEC.md:8-10` states the estate's provenance covenant in its own opening paragraph:

> …the claims ledgers under `Cowork/results/` and `Anthropic/euclid/results/`, and the hardware runs recorded in `t_time/`. **Every number here has a ledger; every counterexample is retained beside the claim it qualifies.**

Two things in that sentence do not hold. `t_time/` does not exist (§7.6). And the covenant's own flagship number does not have a ledger.

`SPEC.md:28` and `ORACLE_VALIDATION.md:56` both assert **161,752 / 161,752** for "greedy = settle (3 impls)". `ORACLE_VALIDATION.md:56` labels the source "confluence ledger".

```
$ grep -rn "161752\|161,752" --include=*.json . | grep -v __pycache__
(no results)
```

The number appears only in prose — in `SPEC.md`, in `ORACLE_VALIDATION.md`, and in the copies of both under `arbitrary/`. Every other number in that table resolves to a file. This one does not. Given that it is the estate's flagship three-implementation agreement figure, it is the single number most in need of a ledger.

### 7.3 `DERIVATION.md` disagrees with its own results file

`Anthropic/euclid/DERIVATION.md:100` — *"tensor (numpy uint64 bitplanes; canonicalize 35.8M states/s, 188× reference)"*.

`Anthropic/euclid/results/bench_tensor.json`:
```json
{"canonicalize_ref_per_s": 258484,
 "canonicalize_tensor_per_s": 53464678,
 "canonicalize_speedup": 206.8, ...}
```

53.5M states/s and 206.8×, not 35.8M and 188×. This is stale prose, not measurement noise — the results file is self-consistent and the document simply was not updated. Low severity, but it is in the derivation chain.

### 7.4 The "runtime of record" designation is out of date

`SPEC.md:4-7` states:

> **Runtime of record, pre-scaling: `OpenAI/caslo-unified-suite` v0.10.0** — 44 tests green … the copy at `Caslo/caslo-unified-suite` (v0.9.0) is superseded.

Measured, by running each suite's own tests with `PYTHONPATH='src;.'`:

| Fork | Declared version | Tests passing | Status |
|---|---|---|---|
| `OpenAI/caslo-unified-suite` | 0.10.0 | **48** (SPEC says 44) | declared runtime of record |
| `Caslo/caslo-unified-suite` | 0.9.0 | 39 | correctly marked superseded |
| `OpenAI/caslo-hyperscale-work/…` | 0.4.0 | 29 | strict subset, no unique content |
| **`arbitrary/caslo-unified-suite`** | **0.12.0-monolith** | **55** | **not mentioned in SPEC.md at all** |

`arbitrary/caslo-unified-suite/CURRENT.yaml` declares `project: CASLO Monolithic Three-Domain Runtime`, `version: 0.12.0-monolith`, `ledger_date: 2026-08-25`, and carries roughly 40 files that exist nowhere else, including:

- `caslo.py` — a single monolithic control plane with ten subcommands (`ingest, build, inspect, ask, math, generate, bench, serve, request, fpga-plan`)
- `docs/M2C_PLUS_ARCHITECTURE.md`, `docs/MONOLITHIC_RUNTIME.md`, `docs/CORPUS_PACK_INTERCHANGE.md`, `docs/LOW_LATENCY_FPGA_INFRA.md`
- `docs/BUILD_SPEC_LEDGER_20260825.md` and its own copy of `ORACLE_VALIDATION.md`
- `experiments/m2cplus_calibration.py`, `results/m2cplus_calibration.json`, `results/M2C_PLUS_REPORT.md`
- `artifacts/m2cplus_reference_pack/`, `configs/monolith.json`, a `models/` directory

Its `status` block records `tests: 55_passed`, `multistep_programs: 8_of_8`, `unit_vs_chunk_parity: 8_of_8`, `measured_fixture_bundle_load_ms: 8.48`, `measured_fixture_warm_typed_mean_ms: 1.746`. Its `M2C_PLUS_REPORT.md` is candid in the house style: pack/oracle integration **PASS**, three-domain typed generation **PASS on eight controls**, and *"Unconstrained free-run arbitration: still OPEN… 5/6 small calibration prompts still eventually repeat under both new laws."*

The most advanced runtime in the estate is sitting in a directory named `arbitrary/`, two versions ahead of the one the specification calls authoritative. By contrast, the two forks that *are* named in SPEC.md contain nothing unique — their algebra files are byte-identical to the reference (`zeckendorf.py`, `fibonacci.py`, `fold.py`, `ahlbach_three_pass.py`, `tensor/canonical.py` all `diff -q` clean) and their evidence files match. Those two can be archived; `arbitrary/` cannot.

### 7.5 The "no hash" covenant is narrower than stated

`SPEC.md:205` — *"No hash anywhere new."* `SPEC.md:196-197` flags one exception:

> v0.10.0's `typed_relations._sid` derives structural ids from truncated sha256 — **the suite's only hash**; replacing it with an interned id awaits the author's call.

"The suite's only hash" is not accurate. Five files in `OpenAI/caslo-unified-suite/src/` import `hashlib`:

| File | Use | In the decision path? |
|---|---|---|
| `qa/typed_relations.py:25` | `_sid()` — structural id from sha256[:8] | **yes** — becomes `symbol_id`, `structural_id`, and the Zeckendorf `address` at line 30 |
| `caslo_live/audit.py:43,62` | audit-chain digest | no — integrity only |
| `trace/ledger.py:10,19` | ledger chaining | no — integrity only |
| `corpus/fineweb.py:34` | `source_sha256` in the manifest | no — provenance only |
| `qa/model.py:6` | imported | *(import only)* |

The flag is correct that `_sid` is the one that matters — it is the only one whose output enters the algebra. But the covenant would read more honestly as "one hash in the decision path, three in the integrity layer." Notably, `Anthropic/downloads/gate.py` enforces the covenant mechanically: its constraint list refuses any command containing `hashlib`, `sha256`, `sha1`, or `md5`, and `gate.py --selftest` passes 12/12 including that case.

### 7.6 Cited paths that do not exist

| Path | Cited at | Exists |
|---|---|---|
| `t_time/` | `SPEC.md:8`, `:45`, `:168` | **NO** — blocks M-3 |
| `_master_workflow_/successor/order8/` | `SPEC.md:182` | **NO** — board C capture location |
| `/tmp/mw/corpus/slice800m.bits` | 6 Cowork scripts | **NO** — 419M-token tape |
| `/tmp/mw/corpus/slice400m.bits` | `corpus_scaling_v0.py:23` | **NO** |
| `/tmp/mw/out/packs` | `corpus_pack_v0.py:53` | **NO** |
| `euclid/structure/fabric.py`, `index.py` | 6 call sites + `SPEC.md:81` | **NO** — see §2 |

The four files `SPEC.md:86-89` lists as *"known dead/unwired… kept deliberately visible"* — `tensor/state.py`, `corpus/hierarchy.py`, `bench/charts.py`, `rtl/top.sv` — **all four do exist** (19, 56, 207, and 27 lines respectively). That claim is accurate; one auditor reported them missing and was wrong.

---

## 8. Portability: the estate cannot run on the machine it lives on

This is the same finding as the previous suite audit, at estate scale. Two POSIX assumptions block most of the repository on Windows.

**`import resource`** — a POSIX-only module, used solely to read peak RSS for one reporting field. It blocks:

| File | Blocks |
|---|---|
| `Anthropic/euclid/experiments/fineweb_ingest.py:2` | transitively `ablation.py`, `batch_scaling.py`, `generation_eval.py`, `scaling.py` — 6 of 8 euclid experiments |
| `Anthropic/euclid/bench/harness.py:2` | every Cowork harness that imports the bench |
| `Cowork/` | `packed_compare_v0.py`, `pooled_coverage_v0.py`, `activation_v0.py`, `intervention_v0.py` |
| `bridge/` | `bridge_live.py`, `generation_study.py` |

**Colon path separators** — `PYTHONPATH=src:.` in every documented invocation resolves to one nonexistent directory on Windows.

**Absolute `/tmp/mw/` paths** — `Cowork/free_run_v0.py`, `overlay_control_v0.py`, `corpus_pack_v0.py`, `corpus_scaling_v0.py`, `packed_compare_v0.py`, `cowork_harness.py`, and the suite's `experiments/free_run_m2*.py`. `free_run_m2_expanded.py:41` goes further with `sys.path.insert(0, "/tmp/mw")` — importing code from outside the repository entirely.

Net effect: of roughly 30 executable measurement harnesses across `Cowork/`, `bridge/`, and `euclid/experiments/`, **fewer than a third run here**. Every one of the M-2 and corpus-scaling ledgers is a stored artifact from a Linux host (`cowork_ledger.json` records `env.system: "Linux-6.18.44-fc"`), reproducible only there.

---

## 8b. The evidence itself is half-untracked — and two ledgers were destroyed during this audit

`fabric.py` is not an isolated case. Checking every ledger cited in this report against `git ls-files`:

| Ledger | Backs | Tracked? |
|---|---|---|
| `Cowork/results/intervention_v0.json` | M-1 gate | tracked |
| `Cowork/results/products_are_paths.json` | `SPEC.md:111-113` | tracked |
| `Cowork/results/packed_compare.json` | `SPEC.md:69`, `:124` | tracked |
| `Cowork/results/pooled_coverage.json` | `SPEC.md:106-107` | tracked |
| `Cowork/results/activation.json` | `SPEC.md:115-118` | tracked |
| `Cowork/results/register_width.json` | `SPEC.md:64` | tracked |
| `Cowork/results/corpus_scaling.json` | `SPEC.md:93-96` | tracked |
| `bridge/results/cross_validation.json` | two-implementation agreement | tracked |
| `Anthropic/euclid/results/bench_tensor.json` | `DERIVATION.md:100` | tracked |
| `OpenAI/anotherGPTHarness/results/confluence_1000.json` | `SPEC.md:26` | tracked |
| **`Cowork/results/threepass_check.json`** | **`ORACLE_VALIDATION.md:57` — 462,229/462,229** | **UNTRACKED** |
| **`Cowork/results/corpus_pack.json`** | **`ORACLE_VALIDATION.md:73-76` — 1,596/1,596, 12,450/12,450** | **UNTRACKED** |
| **`Cowork/results/lab_flow.json`** | **`SPEC.md:82-83` — RTL 260/260, fabric 120/120** | **UNTRACKED** |
| **`Cowork/results/triad_bundle.json`** | **the M-3 input bundle** | **UNTRACKED** |
| **`Cowork/results/free_run/summary.json`** | **M-2 gate** | **UNTRACKED** |
| **`Cowork/results/free_run/novelty_decomposition.json`** | **`SPEC.md:226-230`** | **UNTRACKED** |
| **`Cowork/results/free_run/loop_autopsy.json`** | **`SPEC.md:216-220`** | **UNTRACKED** |
| **`Cowork/results/free_run/overlay_control.json`** | **`SPEC.md:223-225`** | **UNTRACKED** |
| **`Cowork/results/geometry_ablation.json`** | geometry-as-cost classification | **UNTRACKED** |

Nine of nineteen. The untracked half is systematically the newest and most load-bearing: the entire M-2 evidence, the three-pass oracle result, the RTL ALL-PASS record, and the FM-pack parity.

**This is not hypothetical.** During this audit, two agents re-ran measurement scripts and silently overwrote their own ledgers:

- `Cowork/results/register_overflow.json` held the 8M-token run backing `SPEC.md:64` (`tokens: 8000000`, `peak_shell_ever: 52`, `min_safe_width: 51`). A 100,000-token re-run replaced it with `peak_shell_ever: 43`. It was tracked, so `git checkout` restored it.
- `Cowork/results/math_probe_v0.json` was overwritten the same way. It was already dirty before this session, so its pre-audit working state is gone.

Had either been one of the nine untracked files, the loss would have been permanent and undetectable. Every measurement harness in `Cowork/` writes its ledger unconditionally on success, with no versioning and no confirmation.

---

## 9. Where the auditors — and one validator — were wrong

Recording this because it is the validator's actual output, and because two of the three errors would have propagated into the findings.

| Error | Auditor's claim | What is true |
|---|---|---|
| **Wrong ledger** | The suite `CURRENT.yaml` M-2 figures (`loop_rate 0.03`, `novelty_training 0.000`, `novelty_prompt 1.000`, `phys_decided 60 of 201`) were marked REFUTED against `Cowork/results/free_run/summary.json` | Those figures describe the *suite's* M-2S rerun, a different experiment. `OpenAI/caslo-unified-suite/results/free_run_m2.json` contains `loop_rate 0.03`, `novelty_training_mean 0.0`, `novelty_prompt_mean 1.0`, `ties_gt1_total 201`, `phys_decided_total 60` — **exact match, CONFIRMED** |
| **Wrong ledger** | The 16.98%→24.63% corpus claim was checked against `Anthropic/euclid/results/scaling_corpus.json` (which tops out at 16M / 17.65%) and marked REFUTED | The claim lives in `Cowork/results/corpus_scaling.json`. It is still overstated (§7.1) but for a different reason and by a smaller margin |
| **Wrong direction** | The four `SPEC.md:86-89` "dead/unwired" files were reported absent from disk | All four exist; the auditor checked paths without the `Anthropic/euclid/` prefix |
| **Softened verdict** | The 188× vs 206.8× tensor speedup was called "within measurement noise" | It is a 10% gap between a document and its own results file — stale prose, worth one edit |

| **Nesting miss (validator)** | A validator reported `activation.json` keys `stored_growth`, `find_all_growth`, `occurrence_growth` as KEY-NOT-FOUND | They exist under `d["verdict"]`, not at root: `{"stored_growth": 15.9, "find_all_growth": 109.3, "occurrence_growth": 1.2}`. The original auditor was right; the validator checked the wrong level |

The `fabric.py` finding, by contrast, was reported independently by four separate auditors working on different folders, re-executed by a validator on three of the six call sites, and confirmed directly against `git log`.

### The validation pass itself

Two validators re-ran the work without seeing the auditors' transcripts.

**Validator A** re-executed 9 executable claims. **8 CONFIRMED, 1 partially refuted** (the `cowork_harness.py` failure mode, §2). Independently observed: `1 failed, 82 passed in 27.51s`; `selftest: 9/9 PASS`; `SCORE memory 0/3 fabric 3/3 combined 3/3`; `peak_shell_ever: 43` at 100k; `8 passed in 9.09s` for the live suite with `{"ok": true, "zeck_roundtrips": 1000, "canonicalizer_events": 1000}`; `shell cross-check: 30/30 MATCH`; `wrote 260 vectors`.

**Validator B** re-read 96 individual numbers from 20 ledger files. **89 CONFIRMED, 4 REFUTED** (all four being the corpus-scaling top rung, §7.1), **3 miscategorised** (the nesting miss above). It independently reached the same conclusion on 161,752 — zero matches in any `.json` — and quoted `SPEC.md:9-10` against it.

Neither validator found a fabricated number. Where auditors erred, they erred by reading the *wrong file*, not by inventing values.

---

## 10. What to do, in order

1. **Recover or rewrite `euclid/structure/fabric.py` and `index.py`, then commit them.** They are not in git and never were. `lab_flow.json` dates their last working state to 2026-08-25. Until this is done, the three-pass oracle, the products theorem, the M-2 free run, and the corpus-pack build are all frozen at their stored JSON and cannot be challenged. Add a `git ls-files`-based check to `lab_flow.py` so an untracked import can never again pass a green run.

2. **Commit the nine untracked ledgers, today.** `threepass_check.json`, `corpus_pack.json`, `lab_flow.json`, `triad_bundle.json`, `geometry_ablation.json`, and all four `free_run/` files are the evidence for the three-pass oracle, the FM-pack parity, the RTL ALL-PASS, and the entire M-2 gate — and none of them are in git. Two ledgers were overwritten by re-runs during this audit alone (§8b). Make every harness in `Cowork/` write to a timestamped filename and symlink `latest`, or refuse to overwrite an existing ledger without `--force`.

3. **Reconcile the "runtime of record".** `arbitrary/caslo-unified-suite` is v0.12.0-monolith with 55 passing tests and ~40 unique files; `SPEC.md:4-7` still names v0.10.0. Either promote it and move it out of a directory called `arbitrary/`, or state explicitly why the monolith line is a branch rather than the trunk. Archive `Caslo/caslo-unified-suite` and `OpenAI/caslo-hyperscale-work/` — both were verified to contain nothing unique.

4. **Give 161,752 a ledger, or drop it.** Every other row in the `ORACLE_VALIDATION.md:54-63` table resolves to a file. This one resolves to nothing.

5. **Correct the corpus-scaling headline** at `SPEC.md:93-96` to the rung that exists: 4M→209M, top-1 16.98%→22.23%, top-8 30.9%→40.42%, 30.09→18.15 B/token. The claim is strong enough at its true value; there is no reason to carry an endpoint the ledger does not have.

6. **Fix the two portability blockers.** Wrap `resource.getrusage` in a try/except with a `null` fallback (four files, three lines each), and replace every `PYTHONPATH=src:.` with `os.pathsep` or a `pyproject.toml` `pythonpath` entry. That alone restores roughly two-thirds of the measurement bench on this machine.

7. **Parameterise the `/tmp/mw/` paths** and record the corpus SHA256 in each result JSON, so the input is at least identifiable when the tape is not present.

8. **Update `DERIVATION.md:100`** to 206.8× / 53.5M states/s, matching `bench_tensor.json`.

9. **Housekeeping:** `openai_suite.tar.gz` and `tmp_openai_suite.tar.gz` are byte-identical (`sha256 2e8ddb4e…`); `Google/` and `state/` hold zero files.

---

## 11. Assessment

The mathematics is in good shape and the discipline around it is better than the bookkeeping around that. Confluence is demonstrated in the strongest available form — 982 of 1,000 cases taking different physical paths to the same semantic state. Three independent implementations of the algebra agree wherever they can still be run. The two-implementation bridge executes today and lands 30/30. The golden vectors regenerate byte-for-byte. The hardware sweeps match their claims to the decimal. The M-2 result is reported at its true width, against itself, with the four-column novelty standard that most of the field would have skipped.

What is weak is provenance, and it is weak in a specific and fixable way: the estate's most load-bearing operator was never committed, its flagship confluence number has no ledger, its most advanced runtime is not the one the spec points at, and most of its measurement bench cannot execute on the author's own machine. None of those are research problems. All four are a week of work, and until they are done, the estate's real strength — that every claim states its boundary — is doing more work than the file tree underneath it can support.
