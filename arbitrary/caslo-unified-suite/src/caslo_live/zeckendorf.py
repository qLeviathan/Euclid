from __future__ import annotations

from functools import lru_cache


@lru_cache(maxsize=16)
def fib_table(width: int) -> tuple[int, ...]:
    if width < 2:
        return (1,)[:width]
    out = [1, 2]
    while len(out) < width:
        out.append(out[-1] + out[-2])
    return tuple(out)


def encode(n: int) -> tuple[int, ...]:
    """Canonical low-to-high Zeckendorf digits using weights 1,2,3,5,..."""
    if n < 0:
        raise ValueError("Zeckendorf encoding is nonnegative")
    if n == 0:
        return (0,)
    fib = [1, 2]
    while fib[-1] <= n:
        fib.append(fib[-1] + fib[-2])
    if fib[-1] > n:
        fib.pop()
    d = [0] * len(fib)
    for i in range(len(fib) - 1, -1, -1):
        if fib[i] <= n:
            d[i] = 1
            n -= fib[i]
    assert n == 0
    return trim(d)


def decode(digits) -> int:
    d = tuple(int(x) for x in digits)
    fib = fib_table(max(2, len(d)))
    return sum(v * fib[i] for i, v in enumerate(d))


def trim(digits) -> tuple[int, ...]:
    d = list(int(x) for x in digits)
    while len(d) > 1 and d[-1] == 0:
        d.pop()
    return tuple(d or [0])


def is_canonical(digits) -> bool:
    d = tuple(int(x) for x in digits)
    return all(x in (0, 1) for x in d) and all(not (d[i] and d[i + 1]) for i in range(len(d) - 1))


def bitstring(digits) -> str:
    return "".join(str(x) for x in reversed(trim(digits)))
