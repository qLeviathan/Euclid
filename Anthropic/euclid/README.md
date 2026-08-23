# euclid — the CASLO language system, constructed
One law, three realizations, every claim executable.

    MATHEMATICAL REFERENCE ≡ INTEGER TENSOR ≡ RTL        (260/260 golden vectors)

## Run
    bash euclid/scripts/make_slice.sh      # once: slice the corpus of record
    python3 -m euclid selftest             # 9 core proofs, no dependencies
    python3 -m euclid test                 # full suite (pytest, numpy)
    python3 -m euclid demo                 # ingest -> generate -> ledger -> exact replay
    python3 -m euclid generate "text" 40   # prompt the model (tiktoken)
    python3 -m euclid bench-tensor         # 188x canonicalize, 4.2x memory build
    python3 -m euclid longctx              # needles to 131,072; flat step cost
    python3 -m euclid rtl-vectors && python3 -m euclid rtl-sim   # three-way parity
    python3 -m euclid report               # rebuild the lab cockpit from results/

## What is established (numbers in DERIVATION.md, data in results/)
- Canonical arithmetic proved against the oracle; schedules proved semantically
  invariant; the highest-pair schedule removes multiplicity from hardware.
- Order is carried by the append-only fold (injective, byte-exact inverse);
  sum/OR keys measured order-blind.
- Memory = fold-address -> counts; confluent over document batches (mid-document
  split kept as the counterexample). Hash-free realization for scale.
- Live overlay: 12/12 needle recall to gap 131,072; per-step cost flat in
  context (0.09ms @ 32 -> 0.23ms @ 131,072).
- Resolution law v2 = specificity > count > address; the kernel tie-break is a
  RECORDED counterexample (15.08% vs 14.08% held-out top-1).
- Held-out top-1 scales 14.46% -> 17.65% (1M -> 16M train), unsaturated.
- UNRESOLVED (stated, DERIVATION.md sec 10): free-run repetition rep4=0.934.
