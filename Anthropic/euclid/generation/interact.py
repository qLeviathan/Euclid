"""euclid.generation.interact — I(S,c) (Definition 7, Book X).

The candidate interaction is the fold of the candidate onto the state:
append-only on the tape, exact composition on the register. The record keeps
the full realization path of the register composition (rule firings), the
kernel distance, and the changed bits.
"""
from ..algebra.zeckendorf import compose_masks, mask_of, encode_value
from ..algebra.fold import fibcode, tape_set_bits

def interact(state, tid, count):
    tok_mask = mask_of(encode_value(tid + 1))
    reg2, events = compose_masks(state.register, tok_mask, trace=True)
    d_tok = encode_value(tid + 1)[-1]
    d_ctx = state.top_shell()
    return dict(
        tid=tid, count=count,
        d_tok=d_tok, D=abs(d_tok - d_ctx),
        tape_bits_set=tape_set_bits(tid),
        reg_before=state.register, reg_after=reg2,
        reg_changed=bin(state.register ^ reg2).count("1"),
        cascade_firings=len(events),
        cascade_depth=max((e["span"] for e in events), default=0),
    )
