"""Translate Euclid's frozen vectors into literal board requests and expected replies."""
from collections import Counter
from pathlib import Path
import random
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "Anthropic"))
from euclid.algebra.zeckendorf import F, encode_value, mask_of, shells_of
from euclid.structure.fabric import settle

GOLDEN = ROOT / "Anthropic/euclid/rtl/vectors/golden.txt"


def le(x, n):
    return x.to_bytes(n, "little")


def check(ok, message):
    if not ok:
        raise ValueError(message)


def colorlight(board):
    """The reply echoes the sequence, operation and actual operand bytes."""
    base = "ABCD".index(board) * 1000
    for i, line in enumerate(GOLDEN.read_text().splitlines()):
        tag, *fields = line.split()
        if tag == "CAN":
            a, out, fires = fields
            operand = int(a, 16)
            gold = settle(shells_of(operand))
            check(mask_of(gold["shells"]) == int(out, 16)
                  and gold["carries"] == int(fires) and not gold["splits"],
                  f"canonicalizer oracle {i}")
            payload = le(operand, 8)
            result = le(int(out, 16), 8) + le(int(fires), 1)
        elif tag == "FLD":
            tape, length, code, width, out, size = fields
            payload = (le(int(tape, 16), 32) + le(int(length), 2)
                       + le(int(code, 16), 4) + le(int(width), 1))
            check(int(out, 16) == int(tape, 16) | (int(code, 16) << int(length))
                  and int(size) == int(length) + int(width), f"fold oracle {i}")
            result = le(int(out, 16), 32) + le(int(size), 2)
        elif tag == "RSV":
            v, hi, lo, d, winner, tid_hi, tid_lo = fields
            valid, counts, dist = int(v, 16), int(hi + lo, 16), int(d, 16)
            tids = int(tid_hi + tid_lo, 16)
            payload = le(valid, 1) + le(counts, 16) + le(dist, 8) + le(tids, 17)
            lanes = [j for j in range(8) if valid & (1 << j)]
            best = min(lanes, key=lambda j: (-(counts >> (16*j) & 65535),
                       dist >> (8*j) & 255, tids >> (17*j) & 131071, j), default=0)
            check(best == int(winner), f"resolver oracle {i}")
            result = bytes([best | (bool(valid) << 3)])
        else:
            raise ValueError(tag)
        body = tag[0].encode() + le(i + base, 2) + payload.ljust(42, b"\0")
        yield tag, b"EQ" + body, b"ER" + body + result.ljust(34, b"\0")


def hc_pairs():
    """Reproduce the original HC 91 edge cases and 2,000 seed-1 input pairs."""
    even = sum(1 << i for i in range(2, 45, 2))
    odd = sum(1 << i for i in range(3, 45, 2))
    yield from [(0, 0), (even, even), (odd, odd), (even, odd), (even, 0),
                (4, 4), (8, 8), (16, 16), (1 << 44, 1 << 44), (1 << 44, 1 << 43), (4, 8)]
    for k in range(5, 44):
        yield 1 << k, 1 << k
    for k in range(3, 44):
        yield 1 << k, 1 << (k+1)
    rng = random.Random(1)

    def word():
        bits = rng.getrandbits(43) << 2
        return bits & ~(bits << 1)

    for _ in range(2000):
        yield word(), word()


def hc_response(a, b):
    """Mirror HC's descending sweep and independently check its mass and normal form."""
    for x in (a, b):
        check(0 <= x < 1 << 45 and not (x & 3 or x & (x >> 1)), "HC input")
    indices = shells_of(a >> 2) + shells_of(b >> 2)
    mass = sum(map(F, indices))
    oracle = encode_value(mass)
    check(settle(indices)["shells"] == oracle, "settle vs greedy")
    state = Counter(indices)
    fires = 0
    for sweep in range(32):
        previous = fires
        for k in range(46, 1, -1):
            if state[k] and state[k+1]:
                state[k] -= 1
                state[k+1] -= 1
                state[k+2] += 1
            elif state[k] >= 2:
                state[k] -= 2
                state[k+1] += 1
                if k > 2:
                    state[max(2, k-2)] += 1
            else:
                continue
            fires += 1
        if previous == fires:
            check(+state == Counter(oracle) and max(oracle, default=2) <= 46, "HC state")
            return b"\x5c" + le(mask_of(oracle) << 2, 6) + bytes([fires, sweep])
    raise ValueError("HC timeout")


def upduino():
    for i, (a, b) in enumerate(hc_pairs()):
        yield ("edge" if i < 91 else "seed1"), b"\xc5" + le(a, 6) + le(b, 6), hc_response(a, b)
    # Split even and odd shells without overlapping or changing any deposit.
    for line in GOLDEN.read_text().splitlines():
        if not line.startswith("CAN "):
            continue
        _, raw, out, _ = line.split()
        x = int(raw, 16) << 2
        if x >= 1 << 45:
            continue
        a = x & 0x555555555555
        b = x ^ a
        rep = hc_response(a, b)
        check(int.from_bytes(rep[1:7], "little") == int(out, 16) << 2, "shared word")
        yield "shared", b"\xc5" + le(a, 6) + le(b, 6), rep


def cases(board):
    rows = list(upduino() if board == "D-HC" else colorlight(board))
    expected = ({"edge": 91, "seed1": 2000, "shared": 109} if board == "D-HC"
                else {"CAN": 120, "FLD": 60, "RSV": 80})
    check(Counter(row[0] for row in rows) == expected, "unexpected fixture counts")
    return rows
