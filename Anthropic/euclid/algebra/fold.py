"""euclid.algebra.fold — the ordered composition (Definition 4, Book V).

fibcode(t): Zeckendorf bits of (t+1), LSB-first, then a terminating 1. The
domain shift t -> t+1 admits token id 0 (its code is the bare terminator plus
the shell-2 bit of value 1). Because a canonical word never contains adjacent
ones, the terminator of one child against the leading structure of the next
forms the impossible pattern '11' exactly at child boundaries: the comma needs
no length field. This is the load-bearing trick of the estate
(RECONSTRUCTION_VIA_RECURRENCE.md), restated here as the authoritative form.

fold_ordered is INJECTIVE over ordered sequences (proved in tests at exhaustive
small scale and sampled large scale). The tape is append-only: writing token t
sets exactly weight(t+1)+1 bits into fresh cells — the energy argument.

The tape word is carried as (int bits, int length). Level-graded commas for the
hierarchy use runs of (level+1) ones, 0-framed (recursive_fold convention).
"""
from .fibonacci import F
from .zeckendorf import encode_value, SHELL_LO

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
    """Sequence -> single tape word. Returns (bits, length)."""
    bits = 0; length = 0
    for t in tokens:
        b, l = fibcode(t)
        bits |= b << length
        length += l
    return bits, length

def unfold_ordered(bits: int, length: int):
    """Tape word -> token sequence. The exact mechanism of ordered_unfold.sv:
    scan LSB->MSB; on a set bit with the PREVIOUS bit clear, add F(local+2);
    on a set bit with the previous bit set — the '11' terminator — emit the
    accumulator and reset. Exact inverse of fold_ordered."""
    toks = []
    acc = 0; local = 0; prev = 0
    for i in range(length):
        b = (bits >> i) & 1
        if b:
            if prev:                      # terminator: emit, reset
                toks.append(acc - 1)      # undo the t -> t+1 domain shift
                acc = 0; local = 0; prev = 0
            else:
                acc += F(local + SHELL_LO)
                local += 1; prev = 1
        else:
            local += 1; prev = 0
    if acc or prev:
        raise ValueError("truncated tape: unterminated child")
    return toks

def append_token(bits: int, length: int, t: int):
    """Append-only step: the commit path of generation."""
    b, l = fibcode(t)
    return bits | (b << length), length + l

def tape_set_bits(t: int) -> int:
    """Bits SET by appending t: weight(t+1) + 1. The per-token toggle cost."""
    return bin(fibcode(t)[0]).count("1")
