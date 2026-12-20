# ORACLE_VALIDATION — CASLO arithmetic / retrieval / cross-fabric validation

## Definitions

An **oracle** computes the same semantic answer through an implementation that does not share the implementation-under-test's scheduling mechanism.  A **golden transition** is an admitted deposit: input state/multiset, canonical result `N'`, and the physical ledger that produced it.

**Semantic equality** means equal canonical `N'`, value conservation, canonical validity, and legal rewrite rules. **Scheduling equality** means equal cycle counts, firing order, and activity. Semantic equality is mandatory; scheduling equality is owed only when two implementations explicitly claim the same schedule.

## Arithmetic equality chain

```text
Python greedy Zeckendorf oracle
        =
CASLO sparse frontier / settle
        =
Ahlbach–Usatine–Frougny–Pippenger three-pass fixed-sweep oracle
        =
tensor realization
        =
RTL simulation
        =
ECP5 physical capture
        =
Lattice iCE40 physical capture
```

Compare independently:

1. canonical `N'`
2. rewrite legality
3. trace ordering compatibility
4. rules fired
5. stabilization cycles
6. changed positions
7. UART/event stream
8. measured board power

Axes 1–2 are mandatory everywhere.  Axes 3–6 are architecture/schedule dependent. Axis 7 binds a particular wire contract. Axis 8 is the required cross-fabric experiment before any energy claim.

## Estate ledger imported from the 2026-08-25 build specification

These rows are **estate evidence supplied in the build manifest**, not measurements rerun in this container:

- greedy = settle: 161,752 / 161,752
- greedy = settle = three-pass: 462,229 / 462,229 over exhaustive `[0,600]^2`, structured families, and 100k random pairs to `F(85)`
- tensor dual-rail `W=64`: PASS in the estate ladder; the `W=45` overflow at token 610,209 is retained as the counterexample that forced `W=64`
- RTL: 260 + 120 fabric vectors ALL-PASS in the estate ledger
- ECP5: recorded order-8 board capture and selftest
- iCE40: frozen byte-LM control with 1,280-step shadow run at zero divergence
- physical board-power comparison: still pending the meter run

## Cross-lab M-2C+ checks performed in this release

The M-2C+ runtime adds independent checks without overwriting the estate ledger:

- repository: **50 tests passed**, executed as three bounded gates (6 + 16 + 28)
- reference FM substrate vs explicit context-table oracle: **21,018 / 21,018 exact candidate dictionaries**
- FM novelty membership vs explicit order-8 membership: **3,239 / 3,239**
- independent three-pass vs greedy: **10,000 / 10,000 random 80-bit pairs** in the calibration run, in addition to the larger estate ledger
- typed relation IDs on the new branch are compact interned integers `1..R`; the previous truncated-SHA structural ID is not used by M-2C+

## Information-side equality chain

```text
explicit context/count oracle
        =
DOCSEP-aware bidirectional FM corpus pack
        =
frozen captured M-2 long-term query  (when the estate trace is mounted)
```

For every generated token the two ledgers remain separate:

```text
INFORMATION TRACE                          PHYSICAL TRACE
source manifest / shard                    N
  -> DOCSEP tape span                        -> candidate Δ
  -> FM interval                             -> schedule
  -> source locator                          -> R1/R3 events
  -> hierarchy node                          -> N'
  -> typed relation                          -> emitted token
  -> proof DAG
  -> answer clause
```

M-2C+ includes `scripts/replay_m2_trace_against_pack.py`. It accepts direct `history_ids` or token-index `frame_span` / `tape_span` / `context_span` rows and compares exact FM continuation dictionaries. If the estate trace's frame span is byte-addressed rather than token-addressed, only that adapter mapping changes; the pack/retrieval law does not.

## ECP5 × iCE40 rule of record

The board comparison is not “run it on two boards.” It is:

```text
same N + Δ
   -> same canonical N' required
   -> different legal physical schedules/fabrics allowed
   -> capture switching/activity/time/power separately
```

The ECP5 and iCE40 runs must use the same admitted golden transition set. Actual energy is reported only after instrumented wall/rail power with idle subtraction and synchronized token counts. Logical `rules/cycles/touched` remain diagnostics, never joules.
