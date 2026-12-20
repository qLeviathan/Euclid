# Euclid/Cowork — the joint bench (Anthropic side)
### Novel generation and problem solving, measured; started 2026-08-23

## Charter
One question: can the system produce CORRECT novel output — sequences that
never occur in training — for problems whose answers follow from rules?
Primary domains, in order: recursion (the Fibonacci/Lucas family itself),
algebra (identity completion), geometry (lattice-walk problems). Target
corpus after the synthetic ladder: FineMath (HuggingFaceTB/finemath), through
the same streaming store discipline as store10bt.

## Protocol (every eval, no exceptions)
Every question is answered side by side by memory, fabric (simulated), an
optional fabric_hw (measured on real silicon), and combined:
  memory path    — the euclid ladder over observed text (recall; expected
                   to fail on held-out instances: recall is not arithmetic)
  fabric path    — the answer computed by the physical layer itself, in
                   software (carry/split on dual rails; for identity
                   questions the cascade IS the solution procedure)
  fabric_hw path — the same mask-injection operation replayed on a real
                   ECP5 board (currently Board A, running caslo_seed —
                   see hw_fabric.py): ABSORB the two shells, STEP, read
                   the FIRE event back over UART. This is the "hardware is
                   the ground truth" row — a genuine physical measurement,
                   not a simulation of one. Board A's ABSORB opcode
                   currently only accepts shell indices in [2, 28] (a
                   hardcoded range in the flashed bitstream, unrelated to
                   its wider CTX_WIDTH=256); questions outside that range
                   report as out-of-range (`correct: null`), never as a
                   silently-wrong or hidden result.
  combined       — memory proposes surface form, fabric supplies the value
Each row reports: held-out status, novelty (n-gram absence from the training
text), correctness, events used (carries/splits, or hardware FIRE frames),
and replay identity. Claim boundaries per the FAVEL_COWORK_HANDOFF
acceptance gates: no energy words without physical measurement; ties
reported, never hidden.

## Cross-reference: why this domain closes the lego gap
The lego remix produced novel-but-salad under gpt2 because index != role.
In identity text, role IS recoverable: the skeleton of "F(a)+F(b)=F(c)." is
fixed, the slots are numerals, and the filling rule is the recurrence — the
one substitution law where legal implies TRUE. Novel generation and problem
solving become the same measurement here.

## Files
  math_probe_v0.py    recursion-identity probe: held-out F(k)+F(k+1)=?
                      memory vs fabric vs fabric_hw vs combined, novelty-verified
  hw_fabric.py        fabric_hw driver: talks to Board A's caslo_seed
                      bitstream over UART (RESET/ABSORB/STEP protocol),
                      self-contained, no dependency on _master_workflow_
  results/            one JSON per run, ledger-compatible
