"""Light path == authoritative path; determinism; counterexample stays covered."""
import random
from euclid.generation.resolve import resolve
from euclid.generation.interact import interact
from euclid.generation.model import seed_state
from euclid.experiments.generation_eval import light_resolve

def test_light_equals_full():
    random.seed(41)
    for _ in range(200):
        st = seed_state([random.randrange(0, 50257) for _ in range(3)])
        cands = {random.randrange(0, 50257): random.randrange(1, 9)
                 for _ in range(random.randrange(1, 12))}
        full = [interact(st, t, c) for t, c in sorted(cands.items())]
        w, _ = resolve(full)
        lt, _, _, _ = light_resolve(cands, st.top_shell())
        assert w["tid"] == lt

def test_kernel_variant_still_deterministic():
    st = seed_state([5, 9])
    cands = {10: 3, 22: 3, 7: 1}
    full = [interact(st, t, c) for t, c in sorted(cands.items())]
    a, ta = resolve(full, use_kernel=True)
    b, tb = resolve(full, use_kernel=True)
    assert a["tid"] == b["tid"] and ta == tb
