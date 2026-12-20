import random
from caslo_live.zeckendorf import encode,is_canonical
from caslo_live.scheduler import compare_schedules


def random_canonical_near_anchor(rng,width=80,start=20,end=48,density=0.35):
    d=[0]*width
    i=start
    while i<end:
        if rng.random()<density:
            d[i]=1; i+=2
        else:
            i+=1
    while len(d)>1 and d[-1]==0: d.pop()
    assert is_canonical(d)
    return tuple(d)


def test_theorem_l_schedule_semantic_separation():
    rng=random.Random(88)
    different_cost=False
    for _ in range(500):
        state=random_canonical_near_anchor(rng)
        token=rng.randrange(0,258)
        pos=[24+i for i,x in enumerate(encode(token+1)) if x]
        cmp=compare_schedules(state,pos,width=256)
        assert cmp["invariant"]
        costs={r["activity_proxy"] for r in cmp["schedules"]}
        different_cost |= len(costs)>1
    assert different_cost
