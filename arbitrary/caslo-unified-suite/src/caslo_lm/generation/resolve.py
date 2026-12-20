from __future__ import annotations

def resolve(interactions):
    """Deterministic structural ordering, no logits or sampling.

    1) deeper exact context is preferred,
    2) larger observed structural support,
    3) lower measured logical stabilization activity,
    4) lower cycle depth,
    5) lower token ID as final total-order tiebreak.
    """
    rows=list(interactions)
    if not rows: raise ValueError("cannot resolve empty candidate set")
    rows.sort(key=lambda x:(-x.context_depth,-x.support,x.activity_proxy,x.cycles,x.token_id))
    return rows[0]
