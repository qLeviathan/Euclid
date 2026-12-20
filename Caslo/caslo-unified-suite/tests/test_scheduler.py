import random
from caslo_live.canonicalizer import Canonicalizer
from caslo_live.scheduler import compare_schedules
from caslo_live.verification import oracle_after_sparse_delta, settle_serial
from caslo_live.zeckendorf import trim

def test_schedule_invariance_and_serial_oracle():
    rng=random.Random(99); c=Canonicalizer()
    for _ in range(300):
        state=c.snapshot(); ps=sorted(set(rng.randrange(4,180) for _ in range(rng.randrange(1,7))))
        comp=compare_schedules(state,ps)
        assert comp['invariant']
        r=c.inject_positions(ps)
        assert r.state==oracle_after_sparse_delta(state,ps)
        raw=list(state)+[0]*(2048-len(state))
        for p in ps: raw[p]+=1
        serial,_=settle_serial(raw,ps)
        assert trim(serial)==trim(r.state)
