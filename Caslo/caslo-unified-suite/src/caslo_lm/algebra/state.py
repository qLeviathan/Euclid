from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any
from .zeckendorf import encode_value

@dataclass(frozen=True)
class Coordinates:
    address: tuple[int,...]
    n: int = 0
    d: int = 0
    order: int = 0
    level: int = 0
    cycle: int = 0

@dataclass(frozen=True)
class LanguageObject:
    kind: str
    symbol_id: int
    coordinates: Coordinates
    structural_id: int
    children: tuple[int,...] = ()
    metadata: dict[str,Any] = field(default_factory=dict, compare=False)

    @property
    def address(self) -> tuple[int,...]:
        return self.coordinates.address

@dataclass(frozen=True)
class TokenObject(LanguageObject):
    @classmethod
    def from_id(cls, token_id: int, order: int = 0, level: int = 0) -> "TokenObject":
        sid=int(token_id)+1
        return cls(
            kind="token",
            symbol_id=int(token_id),
            coordinates=Coordinates(address=encode_value(sid), n=0, d=1, order=order, level=level, cycle=0),
            structural_id=sid,
        )
