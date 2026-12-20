from __future__ import annotations

def _torch():
    import torch
    return torch

def fib_weights_tensor(width: int,device=None):
    torch=_torch(); vals=[1,2]
    while len(vals)<width: vals.append(vals[-1]+vals[-2])
    vals=vals[:width]
    if vals and vals[-1] >= (1<<62): raise ValueError("int64 tensor realization width exceeds safe Fibonacci range")
    return torch.tensor(vals,dtype=torch.int64,device=device)

def encode_values_tensor(values,width: int=32):
    torch=_torch(); v=torch.as_tensor(values,dtype=torch.int64)
    flat=v.reshape(-1).clone(); w=fib_weights_tensor(width,v.device)
    if (flat<0).any(): raise ValueError("values must be nonnegative")
    if (flat>w[-1]*2).any():
        # conservative capacity guard; exact max is sum of alternating weights.
        from caslo_live.zeckendorf import encode
        mx=int(flat.max().item())
        if len(encode(mx))>width: raise ValueError("value exceeds tensor width")
    out=torch.zeros((flat.numel(),width),dtype=torch.int64,device=v.device)
    rem=flat.clone()
    for i in range(width-1,-1,-1):
        take=rem>=w[i]
        out[:,i]=take.to(torch.int64)
        rem=rem-take.to(torch.int64)*w[i]
    if (rem!=0).any(): raise AssertionError("tensor Zeckendorf encode did not exhaust value")
    return out.reshape(*v.shape,width)

def decode_tensor(digits):
    torch=_torch(); d=torch.as_tensor(digits,dtype=torch.int64); w=fib_weights_tensor(d.shape[-1],d.device)
    return (d*w).sum(dim=-1)
