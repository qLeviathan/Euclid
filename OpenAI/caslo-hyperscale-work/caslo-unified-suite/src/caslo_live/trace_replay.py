from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

from .events import Rule
from .canonicalizer import state_hash32
from .zeckendorf import trim, is_canonical


def _apply_rule(state, rule, i):
    if rule==Rule.SPLIT:
        if state[i]<2: raise AssertionError(f'invalid split at {i}')
        state[i]-=2
        if i==0: state[1]+=1
        elif i==1: state[0]+=1; state[2]+=1
        else: state[i-2]+=1; state[i+1]+=1
    elif rule==Rule.CARRY:
        if not(state[i]>=1 and state[i+1]>=1): raise AssertionError(f'invalid carry at {i}')
        state[i]-=1; state[i+1]-=1; state[i+2]+=1


def verify_trace_events(events, width=2048):
    state=[0]*width; errors=[]; commits=0
    # Group rewrite records by event/cycle because FPGA parallel rules are conceptually simultaneous.
    pending=[]; pending_key=None
    def flush():
        nonlocal pending,pending_key
        if not pending: return
        before=list(state); delta=[0]*width
        # Use an independent per-rule copy to derive deltas, then merge disjoint rules.
        for ev in pending:
            tmp=list(before); _apply_rule(tmp,Rule[ev['rule']],ev['position'])
            for i,(a,b) in enumerate(zip(before,tmp)):
                delta[i]+=b-a
        for i,dv in enumerate(delta):
            if dv: state[i]+=dv
        expected=pending[-1]['state_hash32']
        actual=state_hash32(state)
        if expected!=actual: errors.append(f'hash mismatch event/cycle {pending_key}: {actual:08x}!={expected:08x}')
        pending=[]; pending_key=None
    for ev in events:
        rule=Rule[ev['rule']]
        key=(ev['event_id'],ev['cycle'])
        if rule in (Rule.SPLIT,Rule.CARRY):
            if pending_key is not None and key!=pending_key: flush()
            pending_key=key; pending.append(ev); continue
        flush()
        if rule==Rule.INJECT:
            i=ev['position']; state[i]+=ev.get('aux_a',1)
            if state_hash32(state)!=ev['state_hash32']: errors.append(f'inject hash mismatch seq {ev["seq"]}')
        elif rule==Rule.COMMIT:
            commits+=1
            if not is_canonical(trim(state)): errors.append(f'noncanonical commit event {ev["event_id"]}')
            if state_hash32(state)!=ev['state_hash32']: errors.append(f'commit hash mismatch event {ev["event_id"]}')
    flush()
    return {'ok':not errors,'errors':errors[:20],'commits':commits,'final_state':trim(state),'final_hash32':state_hash32(state)}


def verify_audit_replay(path):
    events=[]
    with Path(path).open() as f:
        for line in f: events.append(json.loads(line)['event'])
    return verify_trace_events(events)
