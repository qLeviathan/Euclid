# ORACLE_VALIDATION — CASLO arithmetic / trace cross-validation

> **Historical record.** For the 20 December 2026 physical results see [E09](hardware/README.md). The new four-board run covers three deterministic RTL primitives. The older order-8, byte language model and power claims below were outside that run.

Definitions first. An **oracle** is an implementation that computes the same
answer by a mechanism sharing nothing with the implementation under test
except the defining identities R1 (F(k)+F(k+1)=F(k+2)) and R3
(2F(k)=F(k+1)+F(k−2)). A **golden transition** is one admitted deposit:
input multiset, canonical result N′, and the physical ledger of the run
that produced it. **Semantic equality** is equality of N′ and of every
value-level invariant; **scheduling equality** is equality of cycle counts,
firing orders, and activity — a stronger claim only owed by implementations
that assert identical scheduling.

## The equality chain

For every admitted golden transition:

```
Python greedy Zeckendorf oracle          (value re-encoding)
        =
CASLO sparse frontier / settle           (global relaxation)
        =
three-pass fixed-sweep oracle            (Ahlbach-Usatine-Frougny-Pippenger
        =                                 pass structure; euclid/algebra/threepass.py)
tensor realization                       (dual-rail W=64)
        =
RTL simulation                           (iverilog)
        =
ECP5 physical capture                    (Colorlight, ecpdap + uartcap)
        =
Lattice iCE physical capture             (board D)
```

## Compare separately — the eight axes

1. canonical N′
2. rewrite legality (every fired rule is R1/R3 at a legal site)
3. trace ordering compatibility (the fired sequence is a legal schedule)
4. rules fired (counts by rule and shell)
5. stabilization cycles
6. changed positions
7. UART / event stream (byte-exact records)
8. measured board power

**Semantic equality (axes 1–2) is mandatory everywhere.**
Axes 3–6 are schedule-dependent: two legal architectures may differ and
both be correct — equality on them is owed only under an explicit
identical-scheduling claim. Axis 7 binds a specific wire format. Axis 8 is
the cross-fabric experiment: same semantic arithmetic → different physical
fabrics (ECP5 vs iCE40) → compare actual switching and energy. **No energy
claim precedes that comparison.**

## Measured status (this estate, as of 2026-08-25)

| Oracle pair | Domain tested | Result |
|---|---|---|
| greedy = settle (3 impls) | confluence ledger | 161,752 / 161,752 |
| greedy = settle = three-pass | [0,600]² exhaustive + structured + 100k random to F(85) | 462,229 / 462,229 (results/threepass_check.json) |
| three-pass internal | same domain | sweep 2 fired 0 times → it is purely the verification stage; max climb 124 steps |
| tensor (dual-rail W=64) | cowork harness ladder | PASS (register_width.json; W=45 overflow found and fixed at token 610,209) |
| RTL simulation | 260 rtl + 120 fabric vectors | ALL-PASS (lab_flow.json) |
| ECP5 physical | board C order-8 capture, 54,272 steps | roundtrip 84.99%, stream ≡ true, 0 ambiguity; selftest 9/9 @ 59.81 MHz |
| iCE40 physical | board D byte LM | 62.8% / 83.7%, shadow 1,280 steps, zero divergence |
| board power (axis 8) | — | PENDING: H11 meter, ECP5-vs-iCE energy comparison |

## The information-side chain (same discipline, other rail)

Retrieval answers get the same treatment as arithmetic answers:

```
n-gram Memory tables  =  FM-index corpus pack  =  M-2 captured trace
```

Measured: 1,596/1,596 long-term-served M-2 steps with exact candidate-dict
equality and empty-orders agreement; resolver re-emits the traced token in
1,596/1,596; novelty agreement FMCount==0 ⟺ train8-miss in 12,450/12,450
windows (results/corpus_pack.json). Consequence: the explicit n-gram tables
and the train8 array are redundant with the pack on the tested domain.

Every generated token therefore carries two chains that must both close:

```
INFORMATION TRACE                    PHYSICAL TRACE
corpus (manifest, span, FM band)     N
  → source passage                     → Δ (deposit multiset Q)
  → hierarchy node                     → schedule
  → typed relation                     → split/carry events (rule, n, d)
  → proof DAG                          → N′
  → answer clause                      → emitted token
```

Hierarchy / typed-relation / proof rows of the information chain are
pending the DOCSEP stream compile (Tier 3–5 of the corpus pack); the
corpus-span and FM rows are live today.

## Cross-fabric rule of record

ECP5 versus iCE is not "run it on two boards." It is: same semantic
arithmetic → different physical fabrics → compare actual switching and
energy. Semantic equality is the gate; scheduling and energy are the
measurements.
