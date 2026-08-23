from __future__ import annotations
from .state import decode_tensor, encode_values_tensor

def fold_tensor(left,right):
    if left.shape != right.shape: raise ValueError("fold tensors must have identical shape")
    vals=decode_tensor(left)+decode_tensor(right)
    return encode_values_tensor(vals,left.shape[-1])
