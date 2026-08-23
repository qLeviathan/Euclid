import random
from caslo_live.canonicalizer import Canonicalizer
from caslo_live.zeckendorf import decode, encode, is_canonical, fib_table

def test_random_injections_match_integer_oracle():
    rng=random.Random(7); c=Canonicalizer(2048); fib=fib_table(2048)
    expected=0
    for _ in range(3000):
        p=rng.randrange(0,256); m=rng.randrange(1,5); expected += m*fib[p]
        r=c.inject(p,m)
        assert decode(r.state)==expected
        assert is_canonical(r.state)
        assert r.state==encode(expected)

def test_low_edge_sequence():
    c=Canonicalizer(); got=[]
    for _ in range(8): got.append(c.inject(0,1).state)
    assert [decode(x) for x in got]==list(range(1,9))
