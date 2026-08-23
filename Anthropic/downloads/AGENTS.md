# NIGHT — agent doctrine

You are working inside a closed action space on one night's objective. Read this
before your first tool call. `gate.py` enforces most of what follows; treat the
rest as binding anyway.

## Objective

Produce, by morning, three artifacts:

1. **An exact detection table** for the fibbinary dark channel — already built,
   `elements_book7_detection.py`. Extend it, do not rewrite it.
2. **A reproduction receipt** showing that turbovec's published GloVe recall
   numbers reproduce unmodified on this machine.
3. **A novelty ledger** placing each ELEMENTS proposition against the constrained-
   coding literature as prior art, extension, or novel.

Track D — the codebook swap and benchmark delta — is a stretch goal and is gated
behind 2. If the night collapses, 1 alone is a result.

## Standing constraints

These are not preferences. A deliverable violating any of them is discarded.

- **No hashing.** No SHA of any family, no MD5, no digest-based verification.
  Verification is integer-exact or byte-exact. A receipt carries a census, not a
  fingerprint.
- **No floating point in verification.** Floats may appear in a quantizer's
  reconstruction levels; they may never appear in a check that decides PASS.
  Use `fractions.Fraction` for rates.
- **No base-2 place value in the representation layer.** No `<<`, no `&` masks,
  no `2**p` scaling in any code touching words, addresses, or table keys. Words
  are digit tuples; values are sums of Fibonacci weights. This is the constraint
  most likely to be violated by accident — check every line that manipulates a
  code.
- **Zeckendorf canonical is the first invariant.** Assume it. Any word carrying
  two adjacent 1 digits is out of the state space, not a value to normalize.
- **Address orientation.** Max Fibonacci index LEFT, min index RIGHT, floor cell
  is F_2. Do not silently re-orient to match a library's convention.
- **Golden vectors are ground truth.** Never overwrite a `*_vectors.hex`.
- **No timeouts** on builds, place-and-route, downloads, or shard runs. Long
  things are allowed to be long.
- **The shell is already Linux.** No `wsl` prefix, no `sudo`.

## Method

- Exhaustive over sampled, always. If a search space is under ~10^6, enumerate it
  and say you enumerated it. If it is not, say which method you used and why.
- One variable at a time. A benchmark delta with two changes in it is not a delta.
- Every gate closes with a receipt: `python3 ledger.py close <track> PASS|FAIL`.
- Report findings, not derivations. The trace belongs in the ledger; the answer
  belongs in the reply.

## Registered verbs

`cargo` `python3` `python` `sqlite3` `git` `maturin` `pip` — and nothing else.
If you need a verb that is not here, stop and ask. Do not route around the gate.

---

# Subagent briefs

## Track B — environment (isolated context, run first, runs long)

Sync the `turbovec` fork. It is 152 commits behind `RyanCodrai/turbovec`; fetch
upstream and report the diff before merging anything.

Build release. Then start the d=1536 dataset download in the background — it is
large and it should be downloading while you work on everything else.

Then run `benchmarks/suite/recall_glove_2bit.py` **completely unmodified** and
compare against the committed `benchmarks/results/recall_glove_2bit.json`.

Report: do the published numbers reproduce, and if not, by how much and on which
metric. Do not fix anything. Do not tune anything. This track's only job is to
establish whether the baseline is trustworthy on this hardware.

**Gate:** reproduction within the paper's stated variance, or a precise statement
of the discrepancy.

## Track C — literature (isolated context, background)

Four sources:

- Cover, "Enumerative Source Encoding," IEEE Trans. IT 19(1):73–77, 1973.
  `https://isl.stanford.edu/people/cover/papers/papers/transIT/0073cove.pdf`
- Kautz, "Fibonacci Codes for Synchronization Control," IEEE Trans. IT 11(2):284–292, 1965.
- Hareedy & Calderbank, "LOCO Codes: Lexicographically-Ordered Constrained Codes,"
  IEEE Trans. IT 66(6):3572–89, 2019.
- arXiv 2405.14570, "A general method for the development of constrained codes."

For each proposition in ELEMENTS Books II–IV, return one row: `proposition |
prior art | extension | novel | citation`. Cite page or theorem number, not just
the paper.

Expect most of the canonicalizer to come back prior art. That is the good
outcome — it is what buys standing. The question you are answering is which
propositions survive, not whether the work is original.

**Specifically settle:** has anyone applied constrained-code unreachability as an
error-detection channel *inside a vector quantizer*? Search the RLL literature
for error detection, and the quantization literature for constrained codebooks,
and report whether the two have ever met.

**Gate:** a citation against every proposition. "Not found" is an acceptable
answer only after you have named where you looked.

## Track D — codebook (gated behind B)

Width 6, 16 symbols from F_8 = 21 admissible codes, 5 spared.

The enumeration already gives the detection-optimal selection: spare five of the
six weight-1 codes. That maximizes detection at 2/3 and is almost certainly *not*
MSE-optimal, because singleton codes sit at useful reconstruction levels.

Your job is the frontier, not a point. For each of the 20,349 possible selections,
compute both the detection count (integer, from the enumeration) and the MSE
against the target Beta marginal (float, reporting only). Return the Pareto set.
Then run `recall_glove_2bit` and `recall_glove_4bit` on the MSE-optimal selection
and on the detection-optimal one, and report both deltas against the Track B
baseline.

The selection rule is a contribution. Do not take lexicographic-first and throw
it away.

**Gate:** two recall deltas, same script, same data, one variable changed.
