from __future__ import annotations

import heapq
from dataclasses import dataclass

from .events import Rule
from .canonicalizer import local_neighborhood
from .zeckendorf import decode, encode, trim, is_canonical, fib_table


def settle_serial(raw_state, init_positions, width=2048):
    d=list(int(x) for x in raw_state)+[0]*8
    if len(d)<width: d += [0]*(width-len(d))
    heap=[]; queued=set(); steps=0
    def check(p):
        if p<0 or p>=width-3: return
        if d[p]>=2 and (0,p) not in queued:
            heapq.heappush(heap,(0,p)); queued.add((0,p))
        if d[p]>=1 and d[p+1]>=1 and (1,p) not in queued:
            heapq.heappush(heap,(1,p)); queued.add((1,p))
    for p in local_neighborhood(init_positions): check(p)
    while heap:
        kind,i=heapq.heappop(heap); queued.discard((kind,i))
        if kind==0:
            if d[i]<2: continue
            d[i]-=2
            if i==0: d[1]+=1
            elif i==1: d[0]+=1; d[2]+=1
            else: d[i-2]+=1; d[i+1]+=1
        else:
            if not(d[i]>=1 and d[i+1]>=1): continue
            d[i]-=1; d[i+1]-=1; d[i+2]+=1
        steps+=1
        for p in local_neighborhood((i,)): check(p)
        if steps>width*16: raise RuntimeError('serial convergence limit')
    return trim(d),steps


def oracle_after_sparse_delta(state, positions):
    fib=fib_table(max(len(state)+16, max(positions, default=0)+16))
    target=decode(state)+sum(fib[p] for p in positions)
    return encode(target)


def verify_commit(state_before, positions, state_after):
    oracle=oracle_after_sparse_delta(state_before,positions)
    return {
        'canonical':is_canonical(state_after),
        'oracle_equal':trim(state_after)==trim(oracle),
        'value_before':decode(state_before),
        'value_after':decode(state_after),
        'value_oracle':decode(oracle),
    }
