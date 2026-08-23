"""euclid.generation.resolve — the structural order on candidates (Def. 8, Book XI).

THE LAW, AS DERIVED (v2 after measurement):

  D0  specificity — longest matching context order (retrieval performs it)
  D1  evidence    — continuation count within that context (integer)
  D2  address     — smallest token id (total order; determinism guarantee)

COUNTEREXAMPLE, RECORDED (Book XXIV discipline): the kernel distinction
(|D| between candidate and register top shells, = sech-kernel rank) was the
v1 ladder's D2. Ablation on 20k held-out FineWeb tokens at 1M train MEASURED
it as harmful: 15.08% top-1 without it vs 14.08% with it. The register
equilibrates (8.27 lit shells), so its top shell carries no predictive
information about the next token; meanwhile gpt2 ids are frequency-ordered,
so smallest-address is itself an evidence prior. The kernel stays available
(use_kernel=True) for the record, and the RTL comparator is unchanged — law
v2 simply drives its distance input with zero.

Every step records the survivor count after each distinction: a tie broken
by address is REPORTED as an equivalence class, so unresolved structure is
data rather than silence.
"""

def resolve(interactions, use_kernel=False):
    """interactions: list of records from interact(). Returns (winner, trace)."""
    if not interactions:
        return None, dict(survivors=[0], law="empty")
    pool = list(interactions)
    surv = [len(pool)]
    cmax = max(r["count"] for r in pool)
    pool = [r for r in pool if r["count"] == cmax]
    surv.append(len(pool))
    if use_kernel:
        dmin = min(r["D"] for r in pool)
        pool = [r for r in pool if r["D"] == dmin]
        surv.append(len(pool))
    winner = min(pool, key=lambda r: r["tid"])
    surv.append(1)
    return winner, dict(survivors=surv, tie_class=len(pool),
                        law="count>kernel>address" if use_kernel
                            else "count>address")
