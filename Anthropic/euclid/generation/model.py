"""euclid.generation.model — G(S_t, M) = (y_{t+1}, S_{t+1})  (Book XII).

generate_step is the single authoritative operation; generate() is its
recursion. The live overlay (Book VIII hierarchy) is a Memory built from the
prompt itself and grown with each emission — long-range recall without
rescanning. Every step emits a complete trace record.
"""
from ..algebra.state import State
from ..memory.store import Memory
from ..memory.retrieve import retrieve
from .interact import interact
from .resolve import resolve

def seed_state(prompt_ids):
    s = State()
    for t in prompt_ids:
        s.commit(t)
    return s

def build_overlay(prompt_ids, K=8):
    ov = Memory(K)
    if len(prompt_ids) > 1:
        ov.observe(prompt_ids)
    return ov

def generate_step(state, memory, overlay=None, trace_sink=None):
    r = retrieve(state, memory, overlay)
    cands = [interact(state, t, c) for t, c in
             sorted(r["candidates"].items())[:64]]
    win, rtrace = resolve(cands)
    if win is None:
        rec = dict(pos=state.n_tokens, tier=None, order=0, emitted=None,
                   n_candidates=0, resolution=rtrace, retrieval_path=r["path"])
        if trace_sink is not None:
            trace_sink.append(rec)
        return None, state
    y = win["tid"]
    rec = dict(pos=state.n_tokens, tier=r["tier"], order=r["order"],
               n_candidates=len(cands), emitted=y,
               count=win["count"], D=win["D"],
               reg_changed=win["reg_changed"], cascade_firings=win["cascade_firings"],
               tape_bits_set=win["tape_bits_set"],
               resolution=rtrace,
               candidates=[(c["tid"], c["count"], c["D"]) for c in cands[:16]])
    if trace_sink is not None:
        trace_sink.append(rec)
    state = state.commit(y)
    return y, state

def generate(prompt_ids, memory, max_new_tokens, overlay=None, trace_sink=None,
             grow_overlay=True):
    state = seed_state(prompt_ids)
    if overlay is None:
        overlay = build_overlay(prompt_ids, memory.K)
    out = []
    hist = list(prompt_ids)
    for _ in range(max_new_tokens):
        y, state = generate_step(state, memory, overlay, trace_sink)
        if y is None:
            break
        out.append(y)
        hist.append(y)
        if grow_overlay and len(hist) >= 2:
            # incremental overlay growth: keys ending at the new token
            from ..algebra.fold import fold_ordered
            i = len(hist) - 2
            for k in range(1, memory.K + 1):
                if i + 1 - k < 0:
                    break
                key = fold_ordered(hist[i + 1 - k:i + 1])
                d = overlay.tables[k].setdefault(key, {})
                d[hist[-1]] = d.get(hist[-1], 0) + 1
    return out, state
