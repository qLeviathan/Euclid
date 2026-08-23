from __future__ import annotations
from .state import decode_tensor, encode_values_tensor

def canonicalize_tensor(transient):
    """Integer tensor oracle realization. Differential tests define semantic parity.

    Current CPU/GPU implementation uses int64 and therefore intentionally caps Fibonacci width.
    """
    vals=decode_tensor(transient)
    return encode_values_tensor(vals,transient.shape[-1])
