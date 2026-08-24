"""euclid.algebra.fold — the packed frame sequence (Definition 4, Book V).

DEFINITIONS.
  t         a token id, t >= 0
  v         its encoded value, v = t + 1
  frame     the variable-length record for one token: the canonical
            Zeckendorf payload of v (LSB first), then one boundary bit
  B         the packed sequence [frame_0][frame_1]...[frame_n], carried as
            (int bits, int length); bit position ascends in sequence order
  boundary  the single set bit closing a frame; it abuts the frame's
            highest payload bit, and canonical form forbids adjacent
            payload bits, so '11' occurs exactly at frame boundaries and
            no delimiter table or length field exists anywhere

fold_ordered is INJECTIVE over ordered sequences (tested exhaustively small,
sampled large). The sequence is append-only: one frame costs weight(v) + 1
set bits in fresh positions — the switching-cost argument. Reverse traversal
of the same structure lives in algebra.rewind (Proposition R1); both
directions read the identical bits.

Large sequences: the big-integer form pays O(|B|) per shift, so the builders
below assemble limbs and convert once — fold and forward decode are linear
in |B|, matching rewind.LimbCursor on the reverse side.
"""
from .fibonacci import F
from .zeckendorf import encode_value, SHELL_LO

M64 = (1 << 64) - 1

_FIBCODE_MEMO = {}

def fibcode(t: int):
    """(bits, length) LSB-first for token id t (encoded at value t+1). Memoised:
    the effective vocabulary is ~50k, so the codec check is exhaustive over it."""
    hit = _FIBCODE_MEMO.get(t)
    if hit is not None:
        return hit
    n = t + 1
    sh = encode_value(n)
    top = sh[-1]
    bits = 0
    for k in sh:
        bits |= 1 << (k - SHELL_LO)
    length = top - SHELL_LO + 1
    bits |= 1 << length            # terminator
    _FIBCODE_MEMO[t] = (bits, length + 1)
    return bits, length + 1

def fold_ordered(tokens):
    """Token sequence -> packed sequence. Returns (bits, length).

    Assembled in 64-bit limbs and converted once, so the cost is linear in
    the encoded size rather than quadratic in it."""
    limbs = [0]
    length = 0
    for t in tokens:
        b, l = fibcode(t)
        need = (length + l + 63) >> 6      # room for this frame, first
        while len(limbs) < need:
            limbs.append(0)
        w, off = length >> 6, length & 63
        limbs[w] |= (b << off) & M64
        rest = b >> (64 - off) if off else 0
        while rest:
            w += 1
            if w == len(limbs):
                limbs.append(0)
            limbs[w] |= rest & M64
            rest >>= 64
        length += l
    bits = 0
    for w in range(len(limbs) - 1, -1, -1):
        bits = (bits << 64) | limbs[w]
    return bits, length

def unfold_ordered(bits: int, length: int):
    """Packed sequence -> token sequence, forward. The mechanism of
    ordered_unfold.sv: scan low to high; a set bit after a clear bit adds
    F(local + SHELL_LO); a set bit after a set bit is the boundary — emit
    the frame's value and reset. Exact inverse of fold_ordered.

    Linear: the sequence is split into limbs once, then every probe is a
    word operation."""
    words = (length + 63) >> 6
    limbs = [(bits >> (64 * w)) & M64 for w in range(words)]
    toks = []
    acc = 0; local = 0; prev = 0
    for w in range(words):
        limb = limbs[w]
        top = min(64, length - 64 * w)
        if limb == 0 and prev == 0:
            local += top
            continue
        for i in range(top):
            if (limb >> i) & 1:
                if prev:                  # boundary: emit the frame
                    toks.append(acc - 1)  # undo the t -> t+1 shift
                    acc = 0; local = 0; prev = 0
                else:
                    acc += F(local + SHELL_LO)
                    local += 1; prev = 1
            else:
                local += 1; prev = 0
    if acc or prev:
        raise ValueError("truncated packed sequence: unterminated frame")
    return toks

def append_token(bits: int, length: int, t: int):
    """Append one frame: the commit path of generation. pop_last in
    algebra.rewind is its exact inverse."""
    b, l = fibcode(t)
    return bits | (b << length), length + l

def tape_set_bits(t: int) -> int:
    """Bits SET by appending t: weight(t+1) + 1. The per-token toggle cost."""
    return bin(fibcode(t)[0]).count("1")
