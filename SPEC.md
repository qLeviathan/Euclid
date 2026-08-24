# CASLO — Build Specification Manifest

Repo of record: `C:\Users\casma\Euclid` (`Anthropic/euclid` = the construction;
`Cowork/` = the measurement bench; `OpenAI/` = cross-lab suites; `bridge/` =
cross-validation). Synthesized 2026-08-25 from the component inventory, the
claims ledgers under `Cowork/results/` and `Anthropic/euclid/results/`, and the
hardware runs recorded in `t_time/`. Every number here has a ledger; every
counterexample is retained beside the claim it qualifies.

---

## 0. Identity and finish line

CASLO is a deterministic language machine: no float, no hash, no matmul, no
gradient. State is a fibbinary register; memory is a fold-word-addressed
relation; computation is two local rewriting rules

    R1 (carry)   F(k) + F(k+1) -> F(k+2)
    R3 (split)   2 F(k)        -> F(k+1) + F(k-2)

with global relaxation to the canonical (Zeckendorf) fixpoint, which is
confluent because mass is conserved and the canonical form is unique.

**The finish line (fixed):** an unseen natural-language prompt enters; CASLO
alone recursively generates a multi-token response whose content demonstrably
depends on distant context; and the identical prompt yields the identical
output in the Python reference, RTL simulation, and physical FPGA.

Gate ledger:
- **M-1 context causality — PASSED** (software): 36/36 A/B interventions flip
  through live state at gaps 128–2,048; both controls 0/36
  (`Cowork/results/intervention_v0.json`).
- **M-2 free run** — OPEN: 500 unseen prompts × 256 tokens through the closed
  loop with the pooled coverage arm; novelty + coherence + context-dependence
  scored; no external model anywhere.
- **M-3 determinism triad** — OPEN: the M-2 run replayed byte-identical on
  iverilog and on the board (t_time shadow protocol is the template: 1,280
  steps zero divergence already demonstrated on the byte LM).

## 1. Vocabulary contract

Ordinary codec language; variables defined before use; equations define a
record, bitfields encode it, streams carry it.

    token t  ->  frame = Zeckendorf payload(t+1) + boundary bit
    B = [frame_0][frame_1]...[frame_n]      the packed sequence (authority)
    '11' occurs exactly at frame boundaries  (no delimiter table exists)

Deprecated vocabulary: child/terminator/fold-tape/top-shell-bit/rewind-arm ->
frame / boundary / packed sequence / highest payload bit / reverse traversal.

## 2. Constants of record

| constant | value | why (measured) | boundary above it |
|---|---|---|---|
| register width W | **64** cells (shells 2..65) | settled top shell grows ~log_phi(tokens): 1M→48, 8M→52; W=45 overflowed at token 610,209; W=64 holds ~4e9 tokens with 13 shells spare at 8M; 409 LUT4, 66.4 MHz single-lane | single-lane timing dies between W=128 (36.5 MHz) and W=144 (22.8 MHz FAIL) |
| SHELL_LO | 2 | F(2)=1 is the lowest usable shell; id 0's frame is '11' | — |
| token store | u16 packed ids | gpt2 vocab 50,257 < 65,536; 9.94B-token store verified bijection_fail=0 | vocab ≥ 65,536 needs a u32 sidecar, not a rewrite |
| ladder depth K | 3 (tensor/disk), 8 (dict) | K=3 keys fit one u64+u16; K=8 measured for the dict path | khi < 2^16 asserted loudly at K=3; K>3 widens the key |
| partition | P=256 radix buckets on low key bits | equal keys share low bits, so per-bucket aggregate = global aggregate; peak RAM = one bucket | P must stay a power of two (asserted) |
| block size | BS=128 rows, per-block byte widths | 128→47.6 bits/row, probes 21× faster, 0/19,996 row differences | — |
| clock | 25 MHz (board oscillator) | the only external clock | exact baud only at 25 MHz / 2^n (divisor 64 = last exact rung recorded) |
| wire format | tape replay: the token's frame, 1.91 B/token | receiver holds R1/R3 and recomputes all else; 653,185 tok/s at 12.5 Mbaud vs fabric 3,211,923 tok/s — gap 3 shells (≈4×) | all-steps (5.94 B/tok) saturates any UART |
| overflow policy | assert loudly, never clamp | the W=45 silent-drop defect is the counterexample (fixed 2026-08-25) | ceiling audit: 10 bounds, each a parameter, loud assert, or growth-on-demand |

## 3. Component map (validated column is the point)

| layer | modules | validation |
|---|---|---|
| algebra | fibonacci (rails + fast doubling), zeckendorf (canonicalize+trace), fold (packed sequence, linear limbs), rewind (Prop. R1 + LimbCursor), shells (σ, headroom), phi (exact ℤ[φ] order; norm≠order kept), products (P1–P4 + routing), fibdelta (delta-from-max-F pools), schedule, state | 10 test files; 83 tests total tree-wide |
| memory/generation | store (fold-keyed counts), retrieve (live-then-longterm ladder), model/interact/resolve (law v2), trace/replay | determinism, context-dependence, replay-exact theorems in tests |
| tensor | canonical (highest-pair batch), fold (windows), memory (sorted arrays), diskmemory (radix partition), packed (delta blocks), dualrail (W=64 planes, 3 exact gates) | parity-tested against dict reference; every-key packed parity |
| structure | fabric (settle = the ONE operator), spine (STATE≠OCCURRENCE≠TRACE, RTL-primitive parity), index/objects/sidecar (role arm) | spine+fabric tested; index/objects/sidecar exercised by role_transfer only |
| rtl | canonicalizer (W param), fold_append, resolver, tb_all + 260 golden vectors | iverilog ALL-PASS; canonicalizer also proven on-board-sized PnR |
| fpga/colorlight | selftest_top (120-vector ROM, LED+UART verdict), uart_tx, fabric/fabric_top (capacity study), LPFs, Makefile (sim/vectors/fabric/flash), make_vectors.py, go/uartcap (+ static linux binary) | `make sim` ALL-PASS in iverilog; bitstream 1,147 LUT4 / 0 BRAM / 59.8 MHz packed |
| bench | harness (Ladder, guard_holdout, rss, pctl), charts | used by every Cowork harness |

Known dead/unwired (kept deliberately visible): `tensor/state.py` (no importer),
`corpus/hierarchy.py` (superseded by `structure/spine.py` — deprecate),
`bench/charts.py` unused by `report.py`, `rtl/top.sv` never simulated (M-3
prerequisite: give it a bench or fold it into the LM top).

## 4. The validated envelope (headline rows; full ledgers in results/)

- Corpus→accuracy: top-1 16.98%→24.63%, top-8 30.9%→42.55% over 4M→300M;
  index cost falls 30.1→17.1 B/token; build ~400–466k tok/s; 419M rung in
  flight. Leakage guard active (the 67.9% self-test-contaminated rung is the
  kept counterexample).
- Memory: dict 2,318 B/tok (RAM-bound at ~3M on 8 GB); tensor 170 B/tok;
  disk-partitioned 17–30 B/tok; packed 47.6 bits/row exact.
- Context: bits/token flat 15.33 across 512→262,144; order-8 addresses ~99%
  unique; needles 12/12 to gap 131,072; dialogue 514 turns, register lit 5–11
  of 64, step cost flat.
- Sequence structure: reverse traversal — tail-16 in 392 µs, pop/append 15 µs;
  fold and forward decode linear (4.5 s at 262k tokens).
- Causality: M-1 36/36 with dead controls. Recursion probe: memory 0/3,
  fabric 3/3 (one carry is the inference step), combined 3/3 novel-6gram.
- Coverage: exact ladder misses order≥2 on 31.2%; depth-1 pools rescue 100%,
  gold present 29.4%, at 82.9 candidates (ranking work, not memory work).
- Roles: role route 69/69 on held-out classes incl. cross-rail transfer at
  support 1; surface route 0/54 at every support — the separation theorem in
  practice. (Claim boundary: roles designed, tables learned.)
- Products: 0 terminal mismatches across the grid — the product identities
  are shortcuts inside the R1/R3 graph; mean saving 82.5×, max 312×;
  admission rule fixed (settled operands, level-admitted, accumulator
  emission, same relaxation, trace records pathway).
- Activation: rare-fact reach touched 47→65 across a 15.9× store; ρ falls
  11×. Counterexamples kept: sig saturation (38×), common-token intersection
  (109× vs occurrence growth 1.2×) — finer posting or topic overlay is the
  open route.
- Fabric: work/token invariant across batch (0.93 carries + 0.42 splits);
  software fabric 2.42M deposits/s at B=4,096 (falls at 16,384 — kept);
  25k part: 34 lanes @ 38.7 MHz PASS; 45k part: 55 @ 26.1 PASS, 89 fits @
  15 MHz FAIL, 144 does not fit; width: W=64 @ 66.4 MHz, 409 LUT4.
- Transport: tape replay 1.91 B/token wins; sparse delta beats full state at
  W=64 (44.9 vs 64 bits; crossover 10.7 cells vs churn 7.5).
- State changes (the energy proxy until a meter): 6.78 firings + 7.48 changed
  cells per token offline; 5.8–7.0 firings/token live; joules/token =
  (wall watts)/(tok/s) awaits the H11 meter reading on hardware.

## 5. Scaling boundaries — what our validated hardware surpasses easily

EASILY SURPASSED (mechanism validated; only time/disk between here and there):
1. **Corpus 300M → 9.94B**: the partitioned+packed index builds at ~450k
   tok/s in <1 GB RAM; the full store is 19.9 GB already on leviathan;
   `Cowork/store_scaling_v0.py` runs it device-side. ~6–8 h wall.
2. **Context 262k → millions**: tape linear, cursor O(tail), retrieval by
   address; no mechanism grows with context except the overlay (linear, by
   design).
3. **Register width at W=64**: 1.7% of the 25k part, 166% timing margin —
   costless insurance; horizon ~4e9 tokens of accumulation.
4. **Index latency at scale**: packed probes 21× faster; RAM-tier the hot
   buckets to recover the 22 µs class at 100M+.
5. **Coverage of unseen contexts**: pools are one indirection table (23–1,510
   ids); silicon cost ≈ a second, coarser address arm — GD-1 unblocked.
6. **Board self-test loop**: bitstream built, sim ALL-PASS, capture tool
   compiled static; the only missing step is a cable and `ecpdap`.

COSTED (one named engineering change each):
- **7. Lanes ≥ 89 at 25 MHz**: pipeline the lane-completion reduction (2-stage tree). Until then 34 (25k) / 55 (45k) are the honest fleet.
- **8. Common-span routing**: bigram postings or the topic overlay (L10 DAG); counterexample already quantified (109×).
- **9. Ranking on rescued candidates**: pools deliver recall; the resolver needs the n-gram-as-ranker law over the union set (measured headroom: top-8 − top-1 ≈ 18 points).

HARD (walls, stated as walls):
- **10.** W=144 single-lane fails 25 MHz; 144 lanes exceeds the 45k part outright.
- **11.** All-steps UART streaming saturates any exact baud — summarize on-chip or use the gigabit PHY (3 shells above the fabric).
- **12.** Find-ALL of common spans is Ω(occurrences) — no route can bound it; bounded activation is claimed only for specific-evidence reach.

## 6. Build order (each with its acceptance gate)

1. **M-2 free run** — harness `Cowork/free_run_v0.py`: 500 held-out prompts,
   256 tokens, resolver = exact-first/pool-fallback, ledger per token
   (tier, order, candidates, firings, cells changed). Gate: ≥95% runs emit
   256 tokens; novel-8gram rate reported; 20-transcript human spot-check;
   every run replay-exact.
2. **H-1 pipelined reduction** — fabric completion tree registered; gate:
   89 lanes ≥ 25 MHz on the 45k part, verified by PnR log in-repo.
3. **M-3 triad** — rtl/top.sv (or LM top) benched; same 20 prompts through
   Python, iverilog, board; gate: byte-identical emissions + matching state
   CRCs (t_time protocol).
4. **S-1B** — `store_scaling_v0.py 1000000000` on leviathan (matched
   oss-cad-suite PATH note applies only to FPGA work; this one is pure
   Python/numpy). Gate: leakage guard green, ledger row appended.
5. **E-1 joules** — H11 power runner + wall meter during a sustained
   generate; gate: tokens/joule with idle-median subtraction, instrument
   metadata recorded.

## 7. Hardware and toolchain map

| asset | state |
|---|---|
| leviathan (WSL) | matched toolchain at `/opt/oss-cad-suite` (yosys 0.45 + nextpnr-ecp5 0.7); distro yosys 0.9 mismatches nextpnr JSON — export PATH first. Go absent: use committed static `go/uartcap_linux_amd64` (WSL + usbipd serial passthrough is the t_time-proven path). openFPGALoader unavailable via apt; `ecpdap` is the proven ECP5 flasher (board C). |
| container (this bench) | yosys 0.33 + nextpnr-ecp5 0.6 + iverilog 12 + go 1.24.7; no GPU (all memory figures are RSS); no serial hardware. |
| board C | ECP5, ecpdap-flashed, order-8 successor captures live in `_master_workflow_/successor/order8/`. |
| board D | UPduino iCE40 byte LM — FROZEN control baseline (62.8%/83.7%, 62.5 tok/s over wire, Gate 3 sealed). Do not reflash. |
| 44k-class parts | LFE5U-45F (CABGA381 assumed — confirm the exact board revision before pinning an LPF). |

## 8. Provenance discipline (unchanged, restated)

No float in any decision path (φ ledger is exact pairs; ordering is integer).
No hash anywhere new. Held-out separation asserted by `guard_holdout` on every
rung. Counterexamples are retained beside the claims they qualify. A bound is
a parameter, a loud assert, or growth on demand — never a silent clamp.
