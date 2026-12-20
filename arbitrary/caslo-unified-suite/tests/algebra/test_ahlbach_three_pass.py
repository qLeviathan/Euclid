from __future__ import annotations

import random

from caslo_lm.algebra.ahlbach_three_pass import add_three_pass
from caslo_lm.algebra.zeckendorf import encode_value


def test_small_exhaustive_three_pass_parity():
    for a in range(0, 256):
        za = encode_value(a)
        for b in range(0, 256):
            zb = encode_value(b)
            assert add_three_pass(za, zb) == encode_value(a + b)


def test_random_large_three_pass_parity():
    rng = random.Random(0xA11BAC4)
    for _ in range(10_000):
        a = rng.randrange(0, 1 << 120)
        b = rng.randrange(0, 1 << 120)
        assert add_three_pass(encode_value(a), encode_value(b)) == encode_value(a + b)


def test_trace_reports_three_pass_structure():
    result, tr = add_three_pass(encode_value(12345), encode_value(67890), trace=True)
    assert result == encode_value(80235)
    assert tr.stage1_windows > 0
    assert tr.rtl_windows > 0
    assert tr.ltr_windows > 0
    assert tr.total_windows == tr.stage1_windows + tr.rtl_windows + tr.ltr_windows
