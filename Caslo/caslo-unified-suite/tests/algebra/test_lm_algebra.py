import random
from caslo_lm.algebra.fibonacci import value
from caslo_lm.algebra.zeckendorf import encode_value,canonicalize,validate
from caslo_lm.algebra.state import TokenObject
from caslo_lm.algebra.fold import fold_ordered


def test_theorem_a_canonical_arithmetic():
    rng=random.Random(1234)
    for _ in range(2000):
        d=[rng.randrange(0,4) for _ in range(rng.randrange(1,20))]
        z=canonicalize(d)
        assert validate(z)
        assert value(z)==value(d)
        assert canonicalize(z)==z
        assert encode_value(value(d))==z


def test_theorem_b_ordered_representation():
    a,b=TokenObject.from_id(65),TokenObject.from_id(66)
    ab=fold_ordered(a,b,order=0,width=64).object
    ba=fold_ordered(b,a,order=0,width=64).object
    assert ab.structural_id != ba.structural_id
    # Physical additive destination may be equal; structural coordinate must preserve order.
