# CASLO — Build Specification Manifest

Repo of record: `C:\Users\casma\Euclid` (`Anthropic/euclid` = the construction;
`Cowork/` = the measurement bench; `OpenAI/` = cross-lab suites; `bridge/` =
cross-validation). **Runtime of record, pre-scaling:** **`OpenAI/caslo-unified-suite`****
v0.10.0** — 44 tests green with the (n, m) delta-gram ladder registered in its
CURRENT.yaml; the copy at `Caslo/caslo-unified-suite` (v0.9.0) is superseded. Synthesized 2026-08-25 from the component inventory, the
claims ledgers under `Cowork/results/` and `Anthropic/euclid/results/`, and the
hardware runs recorded in `t_time/`. Every number here has a ledger; every
counterexample is retained beside the claim it qualifies.

---

## 0. Identity and finish line

CASLO is a deterministic language machine: no float, no hash, no matmul, no
gradient. State is a fibbinary register; memory is a fold-word-addressed
relation; computation is two local rewriting rules

```
R1 (carry)   F(k) + F(k+1) -> F(k+2)
R3 (split)   2 F(k)        -> F(k+1) + F(k-2)
```

with global relaxation to the canonical (Zeckendorf) fixpoint. The precise
verified statement: the implemented rewrite system terminates on the tested
domain, and every tested legal schedule agrees with the independent greedy
Zeckendorf oracle (exhaustive small domains; 1,000-trial randomized schedule
sweeps with 0 semantic disagreements; three independently authored
implementations concur on 161,752/161,752 cases). Mass conservation and
uniqueness of the canonical form explain why one attractor exists; the
schedule-agreement evidence is what supports confluence as implemented.

**The finish line (fixed):** an unseen natural-language prompt enters; CASLO
alone recursively generates a multi-token response whose content demonstrably
depends on distant context; and the identical prompt yields the identical
output in the Python reference, RTL simulation, and physical FPGA.

Gate ledger:

- **M-1 context causality — PASSED** (software): 36/36 A/B interventions flip through live state at gaps 128–2,048; both controls 0/36 (`Cowork/results/intervention_v0.json`).
- **M-2 free run** — OPEN: 500 unseen prompts × 256 tokens through the closed loop with the pooled coverage arm; novelty + coherence + context-dependence scored; no external model anywhere.
- **M-3 determinism triad** — OPEN: the M-2 run replayed byte-identical on iverilog and on the board (t\_time shadow protocol is the template: 1,280 steps zero divergence already demonstrated on the byte LM).

## 1. Vocabulary contract

Ordinary codec language; variables defined before use; equations define a
record, bitfields encode it, streams carry it.

```
token t  ->  frame = Zeckendorf payload(t+1) + boundary bit
B = [frame_0][frame_1]...[frame_n]      the packed sequence (authority)
'11' occurs exactly at frame boundaries  (no delimiter table exists)
```

Deprecated vocabulary: child/terminator/fold-tape/top-shell-bit/rewind-arm ->
frame / boundary / packed sequence / highest payload bit / reverse traversal.

## 2. Constants of record

| constantvaluewhy (measured)boundary above it |                                              |                                                                                                                                                                                |                                                                                                       |
| -------------------------------------------- | -------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ----------------------------------------------------------------------------------------------------- |
| register width W                             | **64** cells (shells 2..65)                  | settled top shell grows \~log\_phi(tokens): 1M→48, 8M→52; W=45 overflowed at token 610,209; W=64 holds \~4e9 tokens with 13 shells spare at 8M; 409 LUT4, 66.4 MHz single-lane | single-lane timing dies between W=128 (36.5 MHz) and W=144 (22.8 MHz FAIL)                            |
| SHELL\_LO                                    | 2                                            | F(2)=1 is the lowest usable shell; id 0's frame is '11'                                                                                                                        | —                                                                                                     |
| token store                                  | u16 packed ids                               | gpt2 vocab 50,257 < 65,536; 9.94B-token store verified bijection\_fail=0                                                                                                       | vocab ≥ 65,536 needs a u32 sidecar, not a rewrite                                                     |
| ladder depth K                               | 3 (tensor/disk), 8 (dict)                    | K=3 keys fit one u64+u16; K=8 measured for the dict path                                                                                                                       | khi < 2^16 asserted loudly at K=3; K>3 widens the key                                                 |
| partition                                    | P=256 radix buckets on low key bits          | equal keys share low bits, so per-bucket aggregate = global aggregate; peak RAM = one bucket                                                                                   | P must stay a power of two (asserted)                                                                 |
| block size                                   | BS=128 rows, per-block byte widths           | 128→47.6 bits/row, probes 21× faster, 0/19,996 row differences                                                                                                                 | —                                                                                                     |
| clock                                        | 25 MHz (board oscillator)                    | the only external clock                                                                                                                                                        | baud is a build parameter (DIV); exact framing at integer divisors of 25 MHz, powers of two preferred |
| wire format                                  | tape replay: the token's frame, 1.91 B/token | receiver holds R1/R3 and recomputes all else; 653,185 tok/s at 12.5 Mbaud vs fabric 3,211,923 tok/s — gap 3 shells (≈4×)                                                       | all-steps (5.94 B/tok) saturates any UART                                                             |
| overflow policy                              | assert loudly, never clamp                   | the W=45 silent-drop defect is the counterexample (fixed 2026-08-25)                                                                                                           | ceiling audit: 10 bounds, each a parameter, loud assert, or growth-on-demand                          |

## 3. Component map (validated column is the point)

| layermodulesvalidation |                                                                                                                                                                                                                                                                                         |                                                                                  |
| ---------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------- |
| algebra                | fibonacci (rails + fast doubling), zeckendorf (canonicalize+trace), fold (packed sequence, linear limbs), rewind (Prop. R1 + LimbCursor), shells (σ, headroom), phi (exact ℤ[φ] order; norm≠order kept), products (P1–P4 + routing), fibdelta (delta-from-max-F pools), schedule, state | 10 test files; 83 tests total tree-wide                                          |
| memory/generation      | store (fold-keyed counts), retrieve (live-then-longterm ladder), model/interact/resolve (law v2), trace/replay                                                                                                                                                                          | determinism, context-dependence, replay-exact theorems in tests                  |
| tensor                 | canonical (highest-pair batch), fold (windows), memory (sorted arrays), diskmemory (radix partition), packed (delta blocks), dualrail (W=64 planes, 3 exact gates)                                                                                                                      | parity-tested against dict reference; every-key packed parity                    |
| structure              | fabric (settle = the ONE operator), spine (STATE≠OCCURRENCE≠TRACE, RTL-primitive parity), index/objects/sidecar (role arm)                                                                                                                                                              | spine+fabric tested; index/objects/sidecar exercised by role\_transfer only      |
| rtl                    | canonicalizer (W param), fold\_append, resolver, tb\_all + 260 golden vectors                                                                                                                                                                                                           | iverilog ALL-PASS; canonicalizer also proven on-board-sized PnR                  |
| fpga/colorlight        | selftest\_top (120-vector ROM, LED+UART verdict), uart\_tx, fabric/fabric\_top (capacity study), LPFs, Makefile (sim/vectors/fabric/flash), make\_vectors.py, go/uartcap (+ static linux binary)                                                                                        | `make sim` ALL-PASS in iverilog; bitstream 1,147 LUT4 / 0 BRAM / 59.8 MHz packed |
| bench                  | harness (Ladder, guard\_holdout, rss, pctl), charts                                                                                                                                                                                                                                     | used by every Cowork harness                                                     |

Known dead/unwired (kept deliberately visible): `tensor/state.py` (no importer),
`corpus/hierarchy.py` (superseded by `structure/spine.py` — deprecate),
`bench/charts.py` unused by `report.py`, `rtl/top.sv` never simulated (M-3
prerequisite: give it a bench or fold it into the LM top).

## 4. The validated envelope (headline rows; full ledgers in results/)

- Corpus→accuracy: top-1 16.98%→24.63%, top-8 30.9%→42.55% over 4M→300M; index cost falls 30.1→17.1 B/token; build \~400–466k tok/s; 419M rung in flight. Leakage guard active (the 67.9% self-test-contaminated rung is the kept counterexample).
- Memory: dict 2,318 B/tok (RAM-bound at \~3M on 8 GB); tensor 170 B/tok; disk-partitioned 17–30 B/tok; packed 47.6 bits/row exact.
- Context: bits/token flat 15.33 across 512→262,144; order-8 addresses \~99% unique; needles 12/12 to gap 131,072; dialogue 514 turns, register lit 5–11 of 64, step cost flat.
- Sequence structure: reverse traversal — tail-16 in 392 µs, pop/append 15 µs; fold and forward decode linear (4.5 s at 262k tokens).
- Causality: M-1 36/36 with dead controls. Recursion probe: memory 0/3, fabric 3/3 (one carry is the inference step), combined 3/3 novel-6gram.
- Coverage: exact ladder misses order≥2 on 31.2%; depth-1 pools rescue 100%, gold present 29.4%, at 82.9 candidates (ranking work, not memory work).
- Roles: role route 69/69 on held-out classes incl. cross-rail transfer at support 1; surface route 0/54 at every support — the separation theorem in practice. (Claim boundary: roles designed, tables learned.)
- Products: 0 terminal mismatches across the grid — the product identities are shortcuts inside the R1/R3 graph; mean saving 82.5×, max 312×; admission rule fixed (settled operands, level-admitted, accumulator emission, same relaxation, trace records pathway).
- Activation: rare-fact reach touched 47→65 across a 15.9× store; ρ falls 11×. Counterexamples kept: sig saturation (38×), common-token intersection (109× vs occurrence growth 1.2×) — finer posting or topic overlay is the open route.
- Fabric: work/token invariant across batch (0.93 carries + 0.42 splits); software fabric 2.42M deposits/s at B=4,096 (falls at 16,384 — kept); 25k part: 34 lanes @ 38.7 MHz PASS; 45k part: 55 @ 26.1 PASS, 89 fits @ 15 MHz FAIL, 144 does not fit; width: W=64 @ 66.4 MHz, 409 LUT4.
- Transport: tape replay 1.91 B/token wins; sparse delta beats full state at W=64 (44.9 vs 64 bits; crossover 10.7 cells vs churn 7.5).
- State changes (the energy proxy until a meter): 6.78 firings + 7.48 changed cells per token offline; 5.8–7.0 firings/token live; joules/token = (wall watts)/(tok/s) awaits the H11 meter reading on hardware.

## 5. Scaling boundaries — what our validated hardware surpasses easily

EASILY SURPASSED (mechanism validated; only time/disk between here and there):

1. **Corpus 300M → 9.94B**: the partitioned+packed index builds at \~450k tok/s in <1 GB RAM; the full store is 19.9 GB already on leviathan; `Cowork/store_scaling_v0.py` runs it device-side. \~6–8 h wall.
2. **Context 262k → millions**: tape linear, cursor O(tail), retrieval by address; no mechanism grows with context except the overlay (linear, by design).
3. **Register width at W=64**: 1.7% of the 25k part, 166% timing margin — costless insurance; horizon \~4e9 tokens of accumulation.
4. **Index latency at scale**: packed probes 21× faster; RAM-tier the hot buckets to recover the 22 µs class at 100M+.
5. **Coverage of unseen contexts**: pools are one indirection table (23–1,510 ids); silicon cost ≈ a second, coarser address arm — GD-1 unblocked.
6. **Board self-test loop**: bitstream built, sim ALL-PASS, capture tool compiled static; the only missing step is a cable and `ecpdap`.

COSTED (one named engineering change each):

- **7. Lanes ≥ 89 at 25 MHz**: pipeline the lane-completion reduction (2-stage tree). Until then 34 (25k) / 55 (45k) are the honest fleet.
- **8. Common-span routing**: bigram postings or the topic overlay (L10 DAG); counterexample already quantified (109×).
- **9. Ranking on rescued candidates**: pools deliver recall; the resolver needs the n-gram-as-ranker law over the union set (measured headroom: top-8 − top-1 ≈ 18 points).

HARD (walls, stated as walls):

- **10.** W=144 single-lane fails 25 MHz; 144 lanes exceeds the 45k part outright.
- **11.** All-steps UART streaming saturates any exact baud — summarize on-chip or use the gigabit PHY (3 shells above the fabric).
- **12.** Find-ALL of common spans is Ω(occurrences) — no route can bound it; bounded activation is claimed only for specific-evidence reach.

## 6. Build order (each with its acceptance gate)

1. **M-2 free run** — harness `Cowork/free_run_v0.py`: 500 held-out prompts, 256 tokens, resolver = exact-first/pool-fallback, ledger per token (tier, order, candidates, firings, cells changed). Gate: ≥95% runs emit 256 tokens; novel-8gram rate reported; 20-transcript human spot-check; every run replay-exact.
2. **H-1 pipelined reduction** — fabric completion tree registered; gate: 89 lanes ≥ 25 MHz on the 45k part, verified by PnR log in-repo.
3. **M-3 triad** — rtl/top.sv (or LM top) benched; same 20 prompts through Python, iverilog, board; gate: byte-identical emissions + matching state CRCs (t\_time protocol).
4. **S-1B** — `store_scaling_v0.py 1000000000` on leviathan (matched oss-cad-suite PATH note applies only to FPGA work; this one is pure Python/numpy). Gate: leakage guard green, ledger row appended.
5. **E-1 joules** — H11 power runner + wall meter during a sustained generate; gate: tokens/joule with idle-median subtraction, instrument metadata recorded.

## 7. Hardware and toolchain map

| assetstate             |                                                                                                                                                                                                                                                                                                                                                                                             |
| ---------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| leviathan (WSL)        | matched toolchain at `/opt/oss-cad-suite` (yosys 0.45 + nextpnr-ecp5 0.7); distro yosys 0.9 mismatches nextpnr JSON — export PATH first. Go absent: use committed static `go/uartcap_linux_amd64` (WSL + usbipd serial passthrough is the t\_time-proven path). openFPGALoader unavailable via apt; `ecpdap` is the proven ECP5 flasher (board C).                                          |
| container (this bench) | yosys 0.33 + nextpnr-ecp5 0.6 + iverilog 12 + go 1.24.7; no GPU (all memory figures are RSS); no serial hardware.                                                                                                                                                                                                                                                                           |
| board C                | ECP5, ecpdap-flashed, order-8 successor captures live in `_master_workflow_/successor/order8/`.                                                                                                                                                                                                                                                                                             |
| board D                | UPduino iCE40 byte LM — FROZEN control baseline (62.8%/83.7%, 62.5 tok/s over wire, Gate 3 sealed). Do not reflash.                                                                                                                                                                                                                                                                         |
| deployment target      | ONE ECP5 board, LFE5U-45F class (44k LUT budget). All sizing in this spec is scaled to that single part: 34–55 lanes today, 89 after the pipelined reduction; W=64 registers; the pooled address arm fits beside the fabric. Flashing: `ecpdap` (the estate-proven path; openFPGALoader unavailable on the lab hosts). CABGA381 assumed — confirm the board revision before pinning an LPF. |

## 7b. Regime distinction (learned on the 2026-08-24 capture)

Two evaluation regimes must never be conflated. ROUNDTRIP: memory built from
the full corpus, prediction may use contexts whose only occurrences are in
the future — the board's 84.99% is this regime (compression/recall). ONLINE:
memory at step t holds strictly steps < t — the deployed 8-or-0 law scores
54.75% there, the full exact backoff ladder 69.77%, and mixed pooled arms are
regime-dependent: decisive at 50,257-ary token alphabets (100% fall-through
rescue), neutral at 256-ary bytes on small corpora. Every ledger states which
regime it measured. One covenant flag, recorded not patched: v0.10.0's
`typed_relations._sid` derives structural ids from truncated sha256 — the
suite's only hash; replacing it with an interned id awaits the author's call.

## 8. Provenance discipline (unchanged, restated)

No float in any decision path (φ ledger is exact pairs; ordering is integer).
No implicit logarithm arithmetic anywhere: shell gaps are quoted as integers
(L(d)) and bracketed by [F(d+1), F(d+2)]; cell addressing is stated as counts
(6 bits names one of 64 cells), never as log expressions the system must trust.
No hash anywhere new. Held-out separation asserted by `guard_holdout` on every
rung. Counterexamples are retained beside the claims they qualify. A bound is
a parameter, a loud assert, or growth on demand — never a silent clamp.

## 9. M-2 calibration and the corpus pack (recorded 2026-08-25)

**The M-2 result, stated at its true width.** M-2 measured the RESOLVER /
ARBITRATION layer, not the CASLO mathematics. Recorded conclusion:

```
finite prompt-local deterministic resolver  =>  eventual attractor
```

— not "CASLO dynamics => looping". With 97.4% of post-onset serves at order
8 and 99.7% unique continuations, the effective map c\_t -> y\_{t+1} ->
c\_{t+1} has one outgoing edge per state on a finite prompt-local vertex
set; a deterministic walk on a finite closed graph must become periodic.
Onset median 7 and period median 34 are measurements of that graph's basin
and orbit structure. Every step of every run conserved both rails and
passed Omega-validity: the canonical dynamics are not implicated.
Intervention record (overlay\_control.json): FROZEN overlay reproduces the
baseline byte-for-byte 40/40 (rebuilds causally inert); NO-LIVE arm is 92%
loop-free but 0% novel (verbatim corpus retrieval). Novelty decomposition
(novelty\_decomposition.json): training novelty 98.6% vs prompt novelty
34.6% — the 64-point gap is prompt-sourced recombination; post-onset state
novelty is exactly 0. Novelty is henceforth reported as FOUR columns
(training / prompt / state / relation) plus orbit period; a single
"novel vs training" number is no longer accepted as exploration evidence.

**Three memory domains (the full design).** The resolver draws candidates
from three domains, none conflated: (1) LIVE / WORKING state — prompt-local
transitions, bounded, transient (M-2 characterized this domain); (2) EXACT
CORPUS SUBSTRATE — the full corpus with exact continuation counts and
source spans (the no-live control characterized its primitive form);
(3) STRUCTURAL / REASONING — hierarchy nodes, typed relations, proof DAG,
recursive derived states (built, not yet in the generation loop). M-2's
attractor is the measured statement that domain 1 alone cannot carry
generation; the no-live arm is the measured statement that domain 2 alone
is retrieval. Domain 3 is the missing third object, and arbitration among
the three is the open design decision — the M-2 baseline stays frozen as
the control against which any new arbitration is judged.

**The corpus is compiled, not resident.** FineWeb (45 TB full split) never
becomes a resident model. It is a source stream compiled once into the pack

```
M = (F, H, R, P)   F exact compressed full-text index (bidirectional
                     FM: token tape + forward BWT/FM + reverse BWT/FM)
                   H hierarchical structural memory (sentence /
                     paragraph / document, content-addressed)
                   R typed relations (CSR sorted integer arrays,
                     delta-coded evidence postings)
                   P provenance (manifest, source locators)
```

while the live inference state stays tiny: X\_t = (N\_t, D\_t, H\_t, tau\_t).
NO explicit giant n-gram table: candidates at any order are FM band
histograms (backoff = shorten the context until the band is non-empty — the
same law, without materializing the universe), and novelty is
FMCount(window) == 0 (the train8 array retires).

**Measured (container ladder, euclid/memory/fmindex.py, corpus\_pack.json).**
Plain packed bit-planes, exact, no hashing on disk; entropy coding deferred
and can only shrink these numbers:

| rungB/tokenfwd buildrev build |       |         |         |
| ----------------------------- | ----- | ------- | ------- |
| 2M tokens                     | 7.684 | 3.9 s   | 3.4 s   |
| 8M                            | 7.382 | 19.8 s  | 18.2 s  |
| 32M                           | 7.306 | 136.0 s | 134.5 s |

Slope at top rung: tape 2.0 + FM\_fwd 2.653 + FM\_rev 2.653 = 7.306 B/token
\= 6.8 GB per 1e9 tokens; nominal 10BT \~ 68 GB (refine with the exact token
count of store10bt/corpus.bits = bytes/2). Parity against the M-2 capture:
1,596/1,596 long-term-served steps with EXACT candidate-dict equality and
empty-orders agreement; resolver re-emits the traced token 1,596/1,596;
novelty parity 12,450/12,450. Tier 0 parquet-level manifest and Tiers 3-5
(hierarchy, relations, proof) require DOCSEP and the HF stream — compiled
device-side or with HF egress; their byte columns are pending-stream, never
guessed.

**Oracle additions (ORACLE\_VALIDATION.md is the document of record).**
Three-pass fixed-sweep Zeckendorf adder (euclid/algebra/threepass.py,
Ahlbach-Usatine-Frougny-Pippenger pass structure): greedy = settle =
three-pass on 462,229/462,229 pairs (exhaustive [0,600]^2 + structured +
100k random to F(85)); sweep 2 fired 0 times on the domain — it is purely
the verification stage of the pipeline. Semantic equality is mandatory
across Python / tensor / RTL / ECP5 / iCE40; cycle and activity equality is
owed only under an identical-scheduling claim; the ECP5-vs-iCE40 comparison
is the required experiment before any energy claim.

**M-2C build order (each with its acceptance gate).**

1. Stream compiler (device / HF egress): FineWeb parquet -> Tier 0 manifest 
   - DOCSEP token tape. Gate: sidecar\_matches\_tape + manifest row per shard.
2. Pack compiler at 10BT calibration scale: bidirectional FM + locators. Gate: continuation-count parity with n-gram tables on a sampled rung, plus the byte table (raw parquet / tape / fwd / rev / locator / hierarchy / relation / provenance, bytes-per-source-byte, bytes/token).
3. Replay the frozen M-2 capture against the pack. Gate: 1,596/1,596 again at full scale.
4. Hierarchy + typed-relation + proof compilers over the DOCSEP tape (suite machinery). Gate: dual-chain provenance record closes for sampled answers (information trace and physical trace both land).
5. Only then: the new arbitration experiment across the three domains, judged against the frozen M-2 baseline.