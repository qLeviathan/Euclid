import random
from euclid.memory.store import Memory
from euclid.generation.model import generate, seed_state, generate_step, build_overlay

TOY = [1, 2, 3, 4, 1, 2, 3, 5, 1, 2, 3, 4, 1, 2, 3, 4]

def test_theorem_e_determinism():
    M = Memory(K=4).observe(TOY)
    a, _ = generate([1, 2], M, 8)
    b, _ = generate([1, 2], M, 8)
    assert a == b and len(a) == 8

def test_ambiguity_is_resolved_and_reported():
    """After [1,2,3]: continuations {4:3, 5:1}. Count law picks 4; the trace
    reports the survivor ladder."""
    M = Memory(K=4).observe(TOY)
    sink = []
    out, _ = generate([1, 2, 3], M, 1, trace_sink=sink)
    assert out == [4]
    assert sink[0]["resolution"]["survivors"][0] >= 2

def test_theorem_d_context_dependence():
    """Changing distant-relevant context changes the continuation."""
    M = Memory(K=6)
    M.observe([7, 7, 100, 41, 8, 8, 3, 100])   # doc A: after ...3,100 -> ?
    M.observe([9, 9, 100, 52, 8, 8, 3, 100])   # doc B
    a, _ = generate([7, 7, 100], M, 1)
    b, _ = generate([9, 9, 100], M, 1)
    assert a == [41] and b == [52]              # order-3 keys separate them

def test_overlay_needle_recall():
    """THEOREM G mechanism: a pair stated once in the prompt is recalled at
    arbitrary distance because the overlay indexed it."""
    filler = [11, 13, 17, 19] * 300             # 1200 tokens of noise
    prompt = [901, 902] + filler + [901]        # needle: 901 -> 902
    M = Memory(K=4)                             # long-term memory knows nothing
    out, _ = generate(prompt, M, 1)
    assert out == [902]

def test_free_run_emits_and_commits():
    M = Memory(K=4).observe(TOY)
    sink = []
    out, st = generate([1, 2], M, 6, trace_sink=sink)
    assert st.n_tokens == 2 + len(out)
    assert all(r["emitted"] == t for r, t in zip(sink, out))
