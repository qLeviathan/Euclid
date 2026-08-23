from __future__ import annotations

def resolve_tensor(support,activity,cycles,token_ids):
    """Batch deterministic resolver matching reference ordering.

    Inputs are [batch,candidates] integer tensors. Returns winning candidate indices.
    """
    import torch
    s=torch.as_tensor(support,dtype=torch.int64); a=torch.as_tensor(activity,dtype=torch.int64)
    c=torch.as_tensor(cycles,dtype=torch.int64); t=torch.as_tensor(token_ids,dtype=torch.int64)
    if not (s.shape==a.shape==c.shape==t.shape): raise ValueError("all resolver tensors need the same shape")
    winners=[]
    for b in range(s.shape[0]):
        idx=min(range(s.shape[1]),key=lambda i:(-int(s[b,i]),int(a[b,i]),int(c[b,i]),int(t[b,i])))
        winners.append(idx)
    return torch.tensor(winners,dtype=torch.int64,device=s.device)
