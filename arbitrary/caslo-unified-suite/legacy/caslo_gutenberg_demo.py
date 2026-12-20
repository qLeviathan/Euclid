from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, asdict
import argparse
import json
import math
from pathlib import Path
from typing import Iterable

BYTE_VOCAB = 256
BOS = 256
EOS = 257
VOCAB_SIZE = 258


def fib_basis_up_to(n: int) -> list[int]:
    """Zeckendorf basis 1, 2, 3, 5, ... up through the largest term <= n."""
    if n < 1:
        return []
    fibs = [1, 2]
    while fibs[-1] < n:
        fibs.append(fibs[-1] + fibs[-2])
    if fibs[-1] > n:
        fibs.pop()
    return fibs


def zeck_encode(n: int) -> tuple[int, ...]:
    """Canonical Zeckendorf bits, little-endian over basis [1,2,3,5,...]."""
    if n < 0:
        raise ValueError("Zeckendorf encoding is defined here for n >= 0")
    if n == 0:
        return (0,)
    fibs = fib_basis_up_to(n)
    bits = [0] * len(fibs)
    rem = n
    for i in range(len(fibs) - 1, -1, -1):
        if fibs[i] <= rem:
            bits[i] = 1
            rem -= fibs[i]
    assert rem == 0
    assert all(not (bits[i] and bits[i + 1]) for i in range(len(bits) - 1))
    return tuple(bits)


def zeck_decode(bits: Iterable[int]) -> int:
    bits = tuple(int(b) for b in bits)
    if not bits:
        return 0
    fibs = [1, 2]
    while len(fibs) < len(bits):
        fibs.append(fibs[-1] + fibs[-2])
    return sum(b * f for b, f in zip(bits, fibs))


def is_canonical(bits: Iterable[int]) -> bool:
    bits = tuple(bits)
    return all(b in (0, 1) for b in bits) and all(
        not (bits[i] and bits[i + 1]) for i in range(len(bits) - 1)
    )


def pad(bits: tuple[int, ...], width: int) -> tuple[int, ...]:
    return bits + (0,) * (width - len(bits))


def xor_flips(a: tuple[int, ...], b: tuple[int, ...]) -> int:
    width = max(len(a), len(b))
    aa, bb = pad(a, width), pad(b, width)
    return sum(x != y for x, y in zip(aa, bb))


def byte_encode(text: str) -> list[int]:
    return [BOS, *text.encode("utf-8"), EOS]


def byte_decode(tokens: Iterable[int]) -> str:
    raw = bytes(t for t in tokens if 0 <= t < 256)
    return raw.decode("utf-8")


def token_address(token: int) -> tuple[int, ...]:
    # +1 reserves Zeck value 0 as an empty/no-token sentinel.
    if not 0 <= token < VOCAB_SIZE:
        raise ValueError(token)
    return zeck_encode(token + 1)


def pack_context(tokens: list[int], width: int) -> int:
    """
    Reference *injective* packer for the last `width` tokens.

    0 = empty slot, token t is digit t+1.  Radix 259 makes every fixed-width
    context exactly reversible.  This is a correctness baseline, not the final
    phi-native ordered fold.
    """
    radix = VOCAB_SIZE + 1  # 259, because 0 is the empty digit
    ctx = tokens[-width:]
    ctx = [-1] * (width - len(ctx)) + ctx
    value = 0
    for t in ctx:
        digit = 0 if t < 0 else t + 1
        value = value * radix + digit
    return value


def unpack_context(value: int, width: int) -> list[int]:
    radix = VOCAB_SIZE + 1
    digits = [0] * width
    for i in range(width - 1, -1, -1):
        value, digits[i] = divmod(value, radix)
    if value:
        raise ValueError("value exceeds requested fixed context width")
    return [d - 1 for d in digits if d != 0]


class DeterministicNGram:
    def __init__(self, order: int = 5):
        if order < 1:
            raise ValueError("order must be >= 1")
        self.order = order
        self.tables: dict[int, dict[tuple[int, ...], Counter[int]]] = {
            n: defaultdict(Counter) for n in range(order)
        }

    def fit(self, tokens: list[int]) -> None:
        for i in range(1, len(tokens)):
            nxt = tokens[i]
            max_ctx = min(self.order - 1, i)
            for n in range(max_ctx + 1):
                ctx = tuple(tokens[i - n : i]) if n else ()
                self.tables[n][ctx][nxt] += 1

    def predict(self, history: list[int]) -> tuple[int, int, int]:
        """Return (next_token, matched_context_length, winning_count)."""
        for n in range(min(self.order - 1, len(history)), -1, -1):
            ctx = tuple(history[-n:]) if n else ()
            counts = self.tables[n].get(ctx)
            if counts:
                # Deterministic: highest count, then lowest token ID.
                nxt, count = min(counts.items(), key=lambda kv: (-kv[1], kv[0]))
                return nxt, n, count
        raise RuntimeError("model has no counts")

    def generate(self, prompt: str, max_new_bytes: int = 160) -> tuple[str, list[dict]]:
        history = [BOS, *prompt.encode("utf-8")]
        emitted: list[int] = []
        trace: list[dict] = []
        for step in range(max_new_bytes):
            nxt, n, count = self.predict(history)
            trace.append({"step": step, "context_order": n, "count": count, "token": nxt})
            if nxt == EOS:
                break
            history.append(nxt)
            emitted.append(nxt)
        return bytes(emitted).decode("utf-8", errors="replace"), trace


@dataclass
class ContextMetrics:
    context_tokens: int
    max_binary_bits: int
    max_zeck_digits: int
    zeck_to_binary_width_ratio: float
    avg_zeck_active_ones: float
    avg_zeck_active_fraction: float
    avg_binary_active_ones: float
    avg_binary_active_fraction: float
    avg_zeck_transition_flips: float
    avg_binary_transition_flips: float
    zeck_to_binary_flip_ratio: float
    max_zeck_transition_flips: int
    max_binary_transition_flips: int
    exact_roundtrip: bool


def _binary_bits(n: int, width: int | None = None) -> tuple[int, ...]:
    if width is None:
        width = max(1, n.bit_length())
    return tuple((n >> i) & 1 for i in range(width))


def context_metrics(tokens: list[int], context_width: int) -> ContextMetrics:
    total_z_ones = total_z_fraction = total_z_flips = 0
    total_b_ones = total_b_fraction = total_b_flips = 0
    max_z_flips = max_b_flips = 0
    max_bin = max_zeck = 0
    exact = True
    steps = 0
    history: list[int] = []
    rows = []
    for tok in tokens:
        history.append(tok)
        packed = pack_context(history, context_width)
        unpacked = unpack_context(packed, context_width)
        expected = history[-context_width:]
        exact &= unpacked == expected
        z = zeck_encode(packed)
        exact &= zeck_decode(z) == packed and is_canonical(z)
        rows.append((packed, z))
        max_bin = max(max_bin, max(1, packed.bit_length()))
        max_zeck = max(max_zeck, len(z))

    prev_z = (0,) * max_zeck
    prev_b = (0,) * max_bin
    for packed, z0 in rows:
        z = pad(z0, max_zeck)
        b = _binary_bits(packed, max_bin)
        z_ones = sum(z)
        b_ones = sum(b)
        z_flips = xor_flips(prev_z, z)
        b_flips = xor_flips(prev_b, b)
        total_z_ones += z_ones
        total_b_ones += b_ones
        total_z_fraction += z_ones / max_zeck
        total_b_fraction += b_ones / max_bin
        total_z_flips += z_flips
        total_b_flips += b_flips
        max_z_flips = max(max_z_flips, z_flips)
        max_b_flips = max(max_b_flips, b_flips)
        prev_z, prev_b = z, b
        steps += 1

    avg_z_flips = total_z_flips / steps
    avg_b_flips = total_b_flips / steps
    return ContextMetrics(
        context_tokens=context_width,
        max_binary_bits=max_bin,
        max_zeck_digits=max_zeck,
        zeck_to_binary_width_ratio=max_zeck / max_bin,
        avg_zeck_active_ones=total_z_ones / steps,
        avg_zeck_active_fraction=total_z_fraction / steps,
        avg_binary_active_ones=total_b_ones / steps,
        avg_binary_active_fraction=total_b_fraction / steps,
        avg_zeck_transition_flips=avg_z_flips,
        avg_binary_transition_flips=avg_b_flips,
        zeck_to_binary_flip_ratio=avg_z_flips / avg_b_flips if avg_b_flips else float('inf'),
        max_zeck_transition_flips=max_z_flips,
        max_binary_transition_flips=max_b_flips,
        exact_roundtrip=exact,
    )


def token_register_metrics(tokens: list[int]) -> dict:
    z_width = max(len(token_address(t)) for t in range(VOCAB_SIZE))
    b_width = math.ceil(math.log2(VOCAB_SIZE))
    prev_z = (0,) * z_width
    prev_b = (0,) * b_width
    z_flips = []
    b_flips = []
    z_ones = []
    b_ones = []
    for t in tokens:
        z = pad(token_address(t), z_width)
        b = _binary_bits(t, b_width)
        z_flips.append(xor_flips(prev_z, z))
        b_flips.append(xor_flips(prev_b, b))
        z_ones.append(sum(z))
        b_ones.append(sum(b))
        prev_z, prev_b = z, b
    avg_zf = sum(z_flips) / len(z_flips)
    avg_bf = sum(b_flips) / len(b_flips)
    return {
        "zeck_register_width": z_width,
        "binary_register_width": b_width,
        "zeck_to_binary_width_ratio": z_width / b_width,
        "avg_zeck_active_ones": sum(z_ones) / len(z_ones),
        "avg_binary_active_ones": sum(b_ones) / len(b_ones),
        "avg_zeck_active_fraction": sum(z_ones) / (len(z_ones) * z_width),
        "avg_binary_active_fraction": sum(b_ones) / (len(b_ones) * b_width),
        "avg_zeck_flips_per_transition": avg_zf,
        "avg_binary_flips_per_transition": avg_bf,
        "zeck_to_binary_flip_ratio": avg_zf / avg_bf if avg_bf else float('inf'),
        "max_zeck_flips_per_transition": max(z_flips),
        "max_binary_flips_per_transition": max(b_flips),
    }


def run(text: str) -> dict:
    tokens = byte_encode(text)
    reconstructed = byte_decode(tokens)

    # Exhaustive address proof for the entire 258-symbol vocabulary.
    address_roundtrip = all(
        zeck_decode(token_address(t)) == t + 1 and is_canonical(token_address(t))
        for t in range(VOCAB_SIZE)
    )
    unique_addresses = len({token_address(t) for t in range(VOCAB_SIZE)}) == VOCAB_SIZE

    model = DeterministicNGram(order=5)
    model.fit(tokens)
    generated, gen_trace = model.generate("Alice ", max_new_bytes=160)

    contexts = [context_metrics(tokens, w) for w in (1, 4, 8, 16, 32)]

    return {
        "input": {
            "characters": len(text),
            "utf8_bytes": len(text.encode("utf-8")),
            "tokens_including_bos_eos": len(tokens),
            "distinct_byte_values": len(set(text.encode("utf-8"))),
        },
        "proofs": {
            "utf8_roundtrip_exact": reconstructed == text,
            "all_258_symbol_addresses_canonical_and_reversible": address_roundtrip,
            "all_258_symbol_addresses_unique": unique_addresses,
            "all_context_pack_roundtrips_exact": all(c.exact_roundtrip for c in contexts),
        },
        "token_register": token_register_metrics(tokens),
        "context_state": [asdict(c) for c in contexts],
        "generation": {
            "prompt": "Alice ",
            "continuation": generated,
            "steps": len(gen_trace),
            "trace_head": gen_trace[:12],
        },
        "interpretation": {
            "flip_count": "activity proxy only; many flips can occur in one FPGA clock",
            "cycle_count": "must come from dependency depth / scheduled RTL, not flip count",
            "context_packer": "exact positional reference baseline; intentionally not claimed as the final phi-native fold",
        },
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("text", nargs="?", default="/mnt/data/alice_sample.txt")
    ap.add_argument("--json", default="/mnt/data/caslo_gutenberg_results.json")
    args = ap.parse_args()

    text = Path(args.text).read_text(encoding="utf-8")
    results = run(text)
    Path(args.json).write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(results, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
