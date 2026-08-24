"""Proposition R1 in practice: reverse traversal equals forward decoding."""
import random
from euclid.algebra.fold import fold_ordered, unfold_ordered, append_token
from euclid.algebra.rewind import (previous_boundary, frame_span, decode_frame,
                                   last_k, reverse_decode, pop_last, LimbCursor)

def seqs_exhaustive():
    V = list(range(13))
    for a in V:
        yield [a]
        for b in V:
            yield [a, b]
            for c in V:
                yield [a, b, c]

def test_reverse_equals_forward_exhaustive_small():
    for seq in seqs_exhaustive():
        bits, length = fold_ordered(seq)
        assert reverse_decode(bits, length) == seq
        assert unfold_ordered(bits, length) == seq

def test_reverse_equals_forward_random_large():
    rng = random.Random(11)
    for _ in range(60):
        n = rng.randint(1, 400)
        seq = [rng.randint(0, 50256) for _ in range(n)]
        bits, length = fold_ordered(seq)
        assert reverse_decode(bits, length) == seq

def test_id0_chains_the_adversarial_case():
    """Runs longer than three bits arise only from id-0 frames (R1 d)."""
    rng = random.Random(3)
    for _ in range(200):
        seq = []
        for _ in range(rng.randint(1, 60)):
            seq += [0] * rng.randint(0, 5)          # '11' chains
            seq.append(rng.choice([0, 3, 5, 8, 1, 20, 33, 88, 2584]))
        bits, length = fold_ordered(seq)
        assert reverse_decode(bits, length) == seq

def test_last_k_matches_tail():
    rng = random.Random(7)
    for _ in range(40):
        seq = [rng.randint(0, 50256) for _ in range(rng.randint(5, 300))]
        bits, length = fold_ordered(seq)
        for k in (1, 2, 3, 8, 16):
            assert last_k(bits, length, k) == seq[-k:]

def test_pop_last_is_exact_inverse_of_append():
    rng = random.Random(5)
    seq = [rng.randint(0, 50256) for _ in range(80)]
    bits, length = fold_ordered(seq)
    for i in range(len(seq) - 1, 0, -1):
        bits, length = pop_last(bits, length)
        assert (bits, length) == fold_ordered(seq[:i])

def test_limb_cursor_parity_and_mutation():
    rng = random.Random(19)
    seq = [rng.randint(0, 50256) for _ in range(500)] + [0, 0, 0, 1, 0]
    bits, length = fold_ordered(seq)
    cur = LimbCursor(bits, length)
    assert cur.last_k(7) == seq[-7:]
    assert cur.last_k(len(seq)) == seq
    assert cur.pop() == seq[-1]
    assert cur.last_k(3) == seq[-4:-1]
    cur.append(seq[-1])
    assert cur.last_k(2) == seq[-2:]
    assert cur.length == length

def test_tentative_append_evaluate_remove():
    """The generation primitive: try a candidate, score, retract."""
    base = [5, 199, 0, 42]
    bits, length = fold_ordered(base)
    for cand in (0, 7, 50256):
        b2, l2 = append_token(bits, length, cand)
        assert last_k(b2, l2, 1) == [cand]
        b3, l3 = pop_last(b2, l2)
        assert (b3, l3) == (bits, length)
