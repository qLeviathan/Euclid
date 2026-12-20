from itertools import combinations_with_replacement

import pytest

from euclid.algebra.fibonacci import F
from euclid.algebra.zeckendorf import encode_value
from euclid.structure.fabric import settle


def test_multisets_match_greedy():
    for size in range(7):
        for indices in combinations_with_replacement(range(2, 10), size):
            total = sum(map(F, indices))
            out = settle(reversed(indices))
            assert out["f_value"] == total
            assert out["shells"] == encode_value(total)
            assert settle(out["shells"]) == dict(
                shells=out["shells"], f_value=total, carries=0, splits=0)


def test_boundary_and_schedule():
    assert settle([2, 2]) == dict(shells=[3], f_value=2, carries=0, splits=1)
    assert settle([3, 3]) == dict(shells=[2, 4], f_value=4, carries=0, splits=1)
    # A low-first carry on 2,3,4 would create a duplicate at shell 4.
    assert settle([2, 3, 4]) == dict(shells=[2, 5], f_value=6, carries=1, splits=0)
    assert settle([2, 2, 3]) == dict(shells=[2, 4], f_value=4, carries=0, splits=2)


def test_reject_invalid_shells():
    for bad in (1, 0, -2, 2.0, "2", True, None):
        with pytest.raises(ValueError):
            settle([2, bad])
