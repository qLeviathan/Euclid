from __future__ import annotations
from functools import lru_cache

@lru_cache(maxsize=64)
def fib_table(width: int) -> tuple[int, ...]:
    """CASLO Fibonacci weights F2=1,F3=2,... in low-to-high storage order."""
    if width <= 0:
        return ()
    out=[1]
    if width==1:
        return tuple(out)
    out.append(2)
    while len(out)<width:
        out.append(out[-1]+out[-2])
    return tuple(out)

def value(digits) -> int:
    d=tuple(int(x) for x in digits)
    w=fib_table(len(d))
    return sum(a*b for a,b in zip(d,w))
