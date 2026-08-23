# Zeckendorf source map for CASLO

This repository now distinguishes **primary mathematical sources** from **external implementation references**.
External repositories are references for differential testing and engineering ideas; they are not imported as authoritative CASLO semantics unless a local test proves parity.

## Primary source: Ahlbach–Usatine–Frougny–Pippenger (2013)

**Efficient Algorithms for Zeckendorf Arithmetic**, Fibonacci Quarterly 51(3), 249–255; arXiv:1207.4497.

CASLO uses the following results directly:

1. A Zeckendorf representation is the unique 0/1 Fibonacci occupancy with no adjacent 1s.
2. Unsigned addition can be normalized in three alternating linear passes.
3. The first pass uses a width-4 moving window to eliminate transient digits 2 and 3:
   - `020x -> 100(x+1)`
   - `030x -> 110(x+1)`
   - `021x -> 110x`
   - `012x -> 101x`
4. The second stage uses `011 -> 100` in one right-to-left pass and one left-to-right pass.
5. Those finite-automaton passes imply combinational networks of linear size and logarithmic depth.
6. Signed addition/subtraction can likewise be organized in alternating finite-state passes, but CASLO does not yet use the paper's signed construction as authoritative.

Local implementation:

- `src/caslo_lm/algebra/ahlbach_three_pass.py`
- `tests/algebra/test_ahlbach_three_pass.py`

The implementation uses a temporary low-end `F1/F0` extension so the stage-1 window can run uniformly through the lower boundary; the final result remains standard `F2=1, F3=2, ...` Zeckendorf form.

## External implementation reference: Rosetta Code / RosettaGit

Public task: **Zeckendorf arithmetic**.

The task explicitly links the Ahlbach et al. paper and contains direct Zeckendorf addition/subtraction/multiplication implementations in several languages. It also highlights the physically important recurrence behavior:

- `10 + 10 = 101` (carry both upward and downward in Fibonacci coordinates),
- `100 + 100 = 1001` (general two-direction carry behavior),
- occurrences of `11` normalize to `100`.

CASLO does **not** copy RosettaGit code into the authoritative modules. It uses the task as an external implementation reference and source of regression examples because repository licensing is not declared in the GitHub metadata retrieved during this build.

Reference repository:

- `ad-si/RosettaGit`
- path: `content/tasks/zeckendorf_arithmetic.md`

## External experimental references: zeckendorf-experiments / zeckendorf-verifier

The public repositories `Anuj-Attri/zeckendorf-experiments` and `Anuj-Attri/zeckendorf-verifier` are not associated with the 2013 paper's authors, but are useful neighboring engineering references.

`zeckendorf-experiments` contains:

- integer ↔ Zeckendorf round-trip utilities,
- local unsigned normalization using multiplicity and adjacent-one rewrite laws,
- native-ish Fibonacci-basis addition/multiplication experiments,
- explicit negative/inconclusive experiment reporting.

`zeckendorf-verifier` provides:

- a Rust/WebSocket verification harness,
- a live frontend,
- energy/entropy observability,
- a clean separation between simulation substrate and experimental arithmetic backend.

CASLO uses these as **harness design references only**. Their physical claims and physics experiments are not imported into the CASLO language-model evidence chain.

## Parallel-addition literature

Ahlbach et al. cite Frougny/Pelantová/Svobodová's parallel-addition work. That line is especially relevant to future FPGA work because it studies constant-time parallel addition with redundant digit alphabets in non-standard numeration systems, including the golden mean.

CASLO should keep two hardware paths separate:

1. **Ahlbach finite-automaton path** — bounded local windows, three semantic passes, O(n) size / O(log n) combinational depth.
2. **CASLO sparse frontier path** — event-driven split/carry activation with traceable scheduling and ordinary-case locality.

The two must land on the same canonical state. Their activity/depth profiles should be compared, not conflated.

## Engineering rule

No external source replaces CASLO's independent greedy Zeckendorf oracle. Every new arithmetic realization must satisfy:

`greedy oracle == Ahlbach three-pass == CASLO local frontier`

for the input class on which parity is claimed.
