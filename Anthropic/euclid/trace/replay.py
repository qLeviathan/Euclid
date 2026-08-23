"""euclid.trace.replay — Replay(trace) = result, exactly (Book XXII)."""
from ..generation.model import generate
from .schema import project

def replay(prompt_ids, memory, n_steps):
    """Re-run and return (tokens, projected trace)."""
    sink = []
    out, _ = generate(prompt_ids, memory, n_steps, trace_sink=sink)
    return out, [project(r) for r in sink]

def verify(prompt_ids, memory, recorded_tokens, recorded_trace):
    out, tr = replay(prompt_ids, memory, len(recorded_tokens))
    return out == list(recorded_tokens) and tr == [project(r) for r in recorded_trace]
