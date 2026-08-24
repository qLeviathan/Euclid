"""euclid.algebra.state — the canonical language state (Books III, IV, VIII).

Derivation (Book IV, executable in tests/test_state_order.py): the canonical
VALUE collapses order (ABC == BCA); the OR register collapses it further and
equilibrates. The minimum additional coordinate that distinguishes every
ordered history is the fold tape. So the state is:

    tape      (bits, length)  — ordered identity; append-only; injective
    register  int mask        — canonical OR-fold; geometric context only
    n_tokens  int             — position
    doc       hierarchy cursors (sentence/paragraph indices)

The register is NOT the identity of the context (it forgets, measured at 8.27
lit shells equilibrium); it exists to price candidates by kernel distance.
"""
from .zeckendorf import compose_masks, shells_of, mask_of, encode_value
from .fold import append_token, fold_ordered

class State:
    __slots__ = ("tape_bits", "tape_len", "register", "n_tokens", "recent")
    # AUTHORITY: the packed frame sequence (self.tape_*) is the state of
    # record; rewind.last_k recovers any suffix from it directly. `recent`
    # is a bounded CACHE of that suffix kept for key-building speed, and
    # verify_recent() proves cache and authority agree.
    RECENT = 16                              # default cache depth for high-order keys

    def __init__(self, recent=None):
        if recent is not None:
            self.RECENT = int(recent)        # per-instance override, no ceiling
        self.tape_bits = 0; self.tape_len = 0
        self.register = 0
        self.n_tokens = 0
        self.recent = []

    def clone(self):
        s = State()
        s.tape_bits, s.tape_len = self.tape_bits, self.tape_len
        s.register, s.n_tokens = self.register, self.n_tokens
        s.recent = list(self.recent)
        return s

    def commit(self, t: int):
        """S_{t+1} = Commit(S_t, y). Append-only tape + canonical register."""
        self.tape_bits, self.tape_len = append_token(self.tape_bits, self.tape_len, t)
        tok_mask = mask_of(encode_value(t + 1))
        self.register, _ = compose_masks(self.register, tok_mask)
        self.n_tokens += 1
        self.recent.append(t)
        if len(self.recent) > self.RECENT:
            self.recent.pop(0)
        return self

    def top_shell(self) -> int:
        m = self.register
        return (m.bit_length() + 1) if m else 0    # shell index = bits-1+2

    def address(self):
        """The context address: (length, tape word). Injective over history."""
        return (self.tape_len, self.tape_bits)

    def key(self, k: int):
        """Order-k retrieval key: fold word of the last k tokens. None if the
        history is shorter than k."""
        if len(self.recent) < k:
            return None
        return fold_ordered(self.recent[-k:])

    def verify_recent(self):
        """Cache == authority: the last |recent| tokens decoded straight from
        the packed sequence equal the cached list."""
        from .rewind import last_k
        got = last_k(self.tape_bits, self.tape_len, len(self.recent))
        return got == list(self.recent)
