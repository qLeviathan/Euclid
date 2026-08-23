"""euclid.trace.schema — the shared record shape across realizations (Book XXII).

A generation step record must reconstruct the step exactly. Required fields:
  pos, tier, order, n_candidates, emitted, count, D, resolution.survivors
Realization-specific extras are permitted; replay compares the REQUIRED set.
"""
REQUIRED = ("pos", "tier", "order", "n_candidates", "emitted")

def project(rec):
    return {k: rec.get(k) for k in REQUIRED}
