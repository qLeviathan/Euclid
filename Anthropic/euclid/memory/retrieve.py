"""euclid.memory.retrieve — R(S,M) and C(S,M) with an inspectable path (Book IX).

Search is coarse-to-fine in specificity: the LIVE overlay (this document's own
observations — the hierarchical context of Book VIII) is consulted before
long-term memory, and within each store the longest matching order wins.
The overlay is why distant recall costs O(K) per step instead of a scan of the
history: the needle was indexed when it was read.
"""

def retrieve(state, memory, overlay=None, K=None):
    K = K or memory.K
    path = []
    tiers = []
    if overlay is not None:
        tiers.append(("live", overlay))
    tiers.append(("longterm", memory))
    for tier_name, M in tiers:
        for k in range(min(K, len(state.recent)), 0, -1):
            key = state.key(k)
            if key is None:
                continue
            d = M.tables[k].get(key)
            path.append(dict(tier=tier_name, order=k, key_len=key[1],
                             hit=bool(d), candidates=len(d) if d else 0))
            if d:
                return dict(tier=tier_name, order=k, key=key,
                            candidates=dict(d), path=path)
    return dict(tier=None, order=0, key=None, candidates={}, path=path)
