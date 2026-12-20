from caslo_live.zeckendorf import encode, decode, is_canonical

def test_roundtrip():
    for n in range(10000):
        z=encode(n); assert is_canonical(z); assert decode(z)==n
