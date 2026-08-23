from __future__ import annotations
from dataclasses import dataclass
from .state import LanguageObject, Coordinates
from .zeckendorf import encode_value, active_positions
from caslo_live.canonicalizer import Canonicalizer


def cantor_pair(a: int, b: int) -> int:
    if a < 0 or b < 0:
        raise ValueError("Cantor pairing requires nonnegative integers")
    s=a+b
    return (s*(s+1))//2+b


def cantor_unpair(z: int) -> tuple[int,int]:
    import math
    w=(math.isqrt(8*z+1)-1)//2
    t=w*(w+1)//2
    b=z-t
    a=w-b
    return a,b

@dataclass(frozen=True)
class FoldResult:
    object: LanguageObject
    physical_state: tuple[int,...]
    trace: tuple[dict,...]
    cycles: int
    rules: int
    touched: int


def fold_ordered(left: LanguageObject, right: LanguageObject, n: int = 0, d: int = 1, order: int = 0, width: int = 2048) -> FoldResult:
    """Authoritative small-object ordered fold.

    Semantic order is carried by an injective structural coordinate (Cantor pair).
    Physical interaction is separately realized as Fibonacci perturbation/canonicalization.
    This separation is deliberate: additive canonical value alone is commutative and cannot encode order.
    """
    sid=cantor_pair(left.structural_id, right.structural_id)+1
    c=Canonicalizer(width)
    # Physical fold uses the left canonical address as the starting fabric, then perturbs with right.
    if len(left.address) > width-4:
        raise ValueError("left address exceeds physical fold width")
    c.load(left.address)
    positions=list(active_positions(right.address, offset=n))
    if not positions:
        physical=c.snapshot(); events=[]; cycles=rules=touched=0
    else:
        r=c.inject_positions(positions)
        physical=r.state; events=[e.to_dict() for e in r.events]; cycles=r.cycles; rules=r.rules; touched=len(r.touched)
    obj=LanguageObject(
        kind="sequence",
        symbol_id=sid,
        coordinates=Coordinates(address=encode_value(sid), n=n, d=d, order=order, level=max(left.coordinates.level,right.coordinates.level)+1, cycle=cycles),
        structural_id=sid,
        children=(left.structural_id,right.structural_id),
    )
    return FoldResult(obj,physical,tuple(events),cycles,rules,touched)
