from __future__ import annotations
from caslo_live.zeckendorf import encode as encode_value, decode as value, is_canonical as validate, trim, bitstring

def canonicalize(digits) -> tuple[int,...]:
    """Authoritative mathematical oracle: preserve integer value, return unique canonical Zeckendorf form."""
    return encode_value(value(digits))

def active_positions(digits, offset: int = 0) -> tuple[int,...]:
    return tuple(offset+i for i,x in enumerate(digits) if int(x))
