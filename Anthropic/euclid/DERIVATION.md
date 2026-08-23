# DERIVATION — the CASLO language system as a chain of necessary constructions
### euclid/ · built 2026-08-23 · every number below is produced by code in this tree

The method (Book XXIV): each mechanism exists because the previous one failed a
measured proposition. Failures are kept as counterexamples, not deleted.

---

## 1. Canonical arithmetic

**DEFINITION.** State Z: multiset over shells k≥2; V(Z)=Σ z_k F_k; canonical iff
z_k∈{0,1}, z_k z_{k+1}=0. Rewrites R1: F(k)+F(k+1)→F(k+2); R3: 2F(k)→F(k+1)+F(k−2).
**CONSTRUCTION.** `algebra/zeckendorf.py` — oracle (`encode_value`, greedy) and
mechanism (`canonicalize`, local rewriting with full event trace).
**PROPOSITIONS PROVED** (`tests/test_algebra.py`): value preservation (400 random
multisets), idempotence, uniqueness = oracle parity (3,999 values + 300 random
compositions), trace completeness.
**CONSEQUENCE.** Address = content. Everything downstream rides on this identity.

## 2. Schedules are physical, semantics are not

**PROPOSITION** (Book XVII). Every maximal firing order reaches the same fixpoint;
orders differ in work. **DEMONSTRATION.** `tests/test_schedule.py` enumerates all
paths on 60 random states: one final state each; work varies.
**SCHEDULE THEOREM** (found while building the tensor path): firing the HIGHEST
adjacent pair first never lands on an occupied site — (k+1,k+2) occupied would
be a higher pair — so a 0/1 register needs no multiplicity counter and no
collision plane. `tensor/canonical.py`, `rtl/canonicalizer.sv` are built on it.
**CONSEQUENCE.** The RTL canonicalizer datapath is one AND, one priority
encoder, three bit-updates per clock.

## 3. Order — the coordinate that had to be added

**NECESSITY.** The canonical value collapses order. Measured here
(`tests/test_state_order.py`): 64 ordered length-3 sequences → sum key gives 10
images, OR-register gives 27; both collide. The estate's own larger measurement:
5,460 sequences → 6 images under OR-fold.
**CONSTRUCTION.** `fibcode(t)`: Zeckendorf bits of t+1, LSB-first, one
terminating 1. Because canonical words never contain `11`, the terminator IS the
child boundary — no length field. `fold_ordered` = concatenation; the tape is
append-only.
**PROPOSITIONS PROVED.** Injectivity: 1,364/1,364 exhaustive (vocab 4, len ≤5) +
1,500 random gpt2-range sequences; byte-exact inverse `unfold_ordered`; incre-
mental append ≡ batch fold.
**CONSEQUENCE.** The ordered state is (tape, register): tape = identity,
register = geometry. Cost of a commit: weight(t+1)+1 bits set into fresh cells —
5.51 toggles/token measured on FineWeb, 83% below a mutating cascade register.

## 4. Memory — the relation and its algebra

**DEFINITION.** M: fold-word of the order-k window (k=1..8) → integer
continuation counts. The CASLO address of the context IS the memory address.
**PROPOSITION (confluence).** Counter addition is a commutative monoid, so
document-respecting batches merge to the sequential result. PROVED.
**COUNTEREXAMPLE (kept).** Splitting inside a document loses cross-cut windows:
`test_counterexample_mid_document_split` FAILS equality, by construction. Legal
batch = whole documents.
**REALIZATIONS.** dict reference (`memory/store.py`); hash-free sorted-address
arrays + binary search (`tensor/memory.py`), parity-tested, 1.1M tokens/s build.

## 5. Context — flat accumulation fails, hierarchy answers

**NECESSITY.** The OR register equilibrates at ~8 lit shells (measured this
session on 30 corpus walks: free studs stop falling at 23/45 by step 12) — it
cannot carry history. **CONSTRUCTION** (Book VIII): the live overlay — a Memory
built from the prompt itself, grown with each emission. Distant observations are
indexed when read, not searched when needed.
**PROPOSITIONS PROVED** (`experiments/long_context.py`): needle recall 12/12 —
identity, ordered, repeated-entity — at gaps 2,048 / 8,192 / 32,768 / 131,072;
per-step cost FLAT: 0.09 ms at context 32 → 0.23 ms at context 131,072.
**CONSEQUENCE.** Structural work per token does not grow with context length.
Setup is one-time O(n) and amortized by the same index.

## 6. Resolution — the law, its counterexample, the law again

**DEFINITION.** ≺_S over candidates. v1: count > kernel |D| > address.
**COUNTEREXAMPLE (measured, kept).** Ablation at 1M train / 20k held-out:
removing the kernel RAISES top-1 from 14.08% to 15.08%. The register
equilibrates, so its top shell predicts nothing; gpt2 ids are frequency-ordered,
so smallest-address is itself evidence. The sech-kernel ranking (which this
session reduced to one rail read, L(2D)+2) remains correct mathematics — it is
simply not a predictor here.
**LAW v2 (authoritative).** specificity > count > address.
`generation/resolve.py` keeps the kernel behind `use_kernel=True`; the RTL
comparator is unchanged (drive its distance input with 0).
**Ablation table** (`results/ablation.json`):
  full ladder 14.08 · −kernel 15.08 · −count 5.76 · cancellation-law 4.52 ·
  −order (sum keys) 1.56 vs fold 13.03 at matched scale · −overlay: needle fails.
Order carries 8.4×; count carries 2.6×; the overlay carries distant recall.

## 7. Generation, determinism, replay

G(S,M) = retrieve → interact → resolve → commit. PROVED: identical inputs give
identical outputs (Theorem E); every step's trace replays exactly (Theorem K);
the demo ledger `results/demo_trace.jsonl` re-verifies on load.

## 8. Three realizations, one law

Golden vectors from the oracle drive all three: Python reference, integer
tensor (numpy uint64 bitplanes; canonicalize 35.8M states/s, 188× reference),
and RTL (iverilog): **260/260 vectors ALL-PASS** across canonicalizer,
fold_append, resolver. `top.sv` chains inject→canonicalize→append.

## 9. What the corpus says at scale

Heaps fit on distinct bigrams: V(N)=2.68·N^0.869 (this session). Held-out
top-1/top-8 on the hash-free realization, orders ≤3:
1M: 14.46/25.95 · 4M: 15.88/29.80 · 8M: 16.80/31.53 · 16M: 17.65/33.04 —
monotone, unsaturated, exactly as the exponent predicts. The wall protocol
(achieved, requested): the cancellation law achieves 0/1000 at every seed at 1M
scale — it cannot pass the first ambiguity; law v2 achieves 653/1000 on one
seed and 0 elsewhere (divergence at step 1 to a more frequent continuation).

## 10. THE UNRESOLVED PROPOSITION (Book XXVIII requirement)

Free-run generation repeats: rep-4 = 0.934 over 200 tokens. Greedy count
resolution enters cycles the overlay then reinforces. The chain requires one
more distinction — a novelty/recency coordinate that breaks cycles without
breaking determinism. It is NOT yet derived. This is the frontier, stated.
