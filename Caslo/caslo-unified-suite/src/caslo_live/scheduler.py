from __future__ import annotations

from dataclasses import dataclass, asdict

from .canonicalizer import Canonicalizer
from .zeckendorf import trim


@dataclass
class ScheduleMetrics:
    schedule: str
    phases: int
    cycles: int
    rules: int
    touched: int
    injections: int
    activity_proxy: int
    final_state: tuple[int, ...]

    def to_dict(self):
        d=asdict(self); d['final_state']=''.join(map(str,reversed(trim(self.final_state)))); return d


def run_schedule(initial_state, positions, schedule='simultaneous', width=2048):
    positions=list(positions)
    if schedule=='simultaneous': groups=[positions]
    elif schedule=='low_to_high': groups=[[p] for p in sorted(positions)]
    elif schedule=='high_to_low': groups=[[p] for p in sorted(positions, reverse=True)]
    else: raise ValueError(schedule)
    c=Canonicalizer(width); c.load(initial_state)
    cycles=rules=injections=0; touched=set()
    for g in groups:
        if not g: continue
        r=c.inject_positions(g) if len(g)>1 else c.inject(g[0],1)
        cycles += r.cycles; rules += r.rules; injections += len(g); touched.update(r.touched)
    # Explicitly a ranking proxy, not joules.
    activity=injections + rules*2 + cycles + len(touched)
    return ScheduleMetrics(schedule,len(groups),cycles,rules,len(touched),injections,activity,c.snapshot())


def compare_schedules(initial_state, positions, width=2048):
    rows=[run_schedule(initial_state,positions,s,width) for s in ('simultaneous','low_to_high','high_to_low')]
    invariant=all(r.final_state==rows[0].final_state for r in rows[1:])
    best=min(rows,key=lambda r:(r.activity_proxy,r.cycles,r.rules,r.phases))
    return {'invariant':invariant,'best':best.schedule,'schedules':[r.to_dict() for r in rows]}
