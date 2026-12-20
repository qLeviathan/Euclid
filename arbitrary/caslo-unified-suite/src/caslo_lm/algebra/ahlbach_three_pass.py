from __future__ import annotations

"""Ahlbach–Usatine–Frougny–Pippenger three-pass Zeckendorf addition.

This module implements the unsigned addition construction from:
  C. Ahlbach, J. Usatine, C. Frougny, N. Pippenger,
  "Efficient Algorithms for Zeckendorf Arithmetic", Fibonacci Quarterly 51(3), 2013.

Inputs/outputs use CASLO's LSB-first digit convention: index 0 represents F_2=1,
index 1 represents F_3=2, and so on.  Internally the paper's moving-window
algorithm is executed MSB-first.

The implementation is intentionally independent of CASLO's local frontier
canonicalizer so it can serve as a differential oracle for addition and as a
hardware-oriented reference for a bounded-window implementation.
"""

from dataclasses import dataclass
from typing import Iterable

from .zeckendorf import validate, value


@dataclass(frozen=True)
class PassTrace:
    stage1_windows: int
    stage1_rewrites: int
    cleanup_rewrites: int
    rtl_windows: int
    rtl_rewrites: int
    ltr_windows: int
    ltr_rewrites: int

    @property
    def total_windows(self) -> int:
        return self.stage1_windows + self.rtl_windows + self.ltr_windows

    @property
    def total_rewrites(self) -> int:
        return self.stage1_rewrites + self.cleanup_rewrites + self.rtl_rewrites + self.ltr_rewrites


def _trim_lsb(digits: Iterable[int]) -> tuple[int, ...]:
    d = [int(x) for x in digits]
    while len(d) > 1 and d[-1] == 0:
        d.pop()
    return tuple(d or [0])


def _msb(digits: Iterable[int], width: int) -> list[int]:
    d = list(_trim_lsb(digits))
    if len(d) < width:
        d.extend([0] * (width - len(d)))
    return list(reversed(d))


def _from_msb(digits: list[int]) -> tuple[int, ...]:
    # Strip only value-free leading zeros (MSB side), then convert to LSB-first.
    i = 0
    while i < len(digits) - 1 and digits[i] == 0:
        i += 1
    return _trim_lsb(reversed(digits[i:]))


def add_three_pass(a: Iterable[int], b: Iterable[int], *, trace: bool = False):
    """Add canonical Zeckendorf words using the three-pass finite-automaton law.

    To make the right boundary uniform, this implementation follows the standard
    implementation trick discussed in expositions of the paper: temporarily extend
    the representation below F_2 with F_1=1 and F_0=0.  The four-position stage-1
    rules can then run to completion without bespoke right-edge pattern code.  F_0
    is discarded; any F_1 occupancy is moved to F_2 (same value) before the final
    left-to-right 011->100 pass.
    """
    a = _trim_lsb(a)
    b = _trim_lsb(b)
    if not validate(a) or not validate(b):
        raise ValueError("add_three_pass requires canonical Zeckendorf operands")

    width = max(len(a), len(b))
    A = _msb(a, width)
    B = _msb(b, width)
    core = [x + y for x, y in zip(A, B)]

    # Layout, MSB -> LSB: [sentinel/high carry ..., F_2, F_1(dummy), F_0(dummy)].
    # Two leading zeros give stage 1 room for a carry beyond the current MSB.
    s = [0, 0] + core + [0, 0]

    stage1_windows = stage1_rewrites = 0
    for i in range(0, len(s) - 3):
        stage1_windows += 1
        a0, a1, a2, x = s[i : i + 4]
        if (a0, a1, a2) == (0, 2, 0) and x in (0, 1, 2):
            s[i : i + 4] = [1, 0, 0, x + 1]
            stage1_rewrites += 1
        elif (a0, a1, a2) == (0, 3, 0) and x in (0, 1, 2):
            s[i : i + 4] = [1, 1, 0, x + 1]
            stage1_rewrites += 1
        elif (a0, a1, a2) == (0, 2, 1):
            s[i : i + 4] = [1, 1, 0, x]
            stage1_rewrites += 1
        elif (a0, a1, a2) == (0, 1, 2):
            s[i : i + 4] = [1, 0, 1, x]
            stage1_rewrites += 1

    if any(x not in (0, 1) for x in s):
        raise AssertionError(f"stage 1 failed to eliminate transient digits: {s}")

    # Stage 2a: paper's right-to-left pass, 011 -> 100.
    rtl_windows = rtl_rewrites = 0
    for i in range(len(s) - 3, -1, -1):
        rtl_windows += 1
        if s[i : i + 3] == [0, 1, 1]:
            s[i : i + 3] = [1, 0, 0]
            rtl_rewrites += 1

    # F_1 and F_2 both have value 1 in the temporary extension. Move a residual
    # F_1 digit into F_2. F_0 has value zero and is discarded.
    # s[-3]=F_2, s[-2]=F_1, s[-1]=F_0.
    cleanup_rewrites = 0
    if s[-2]:
        if s[-3]:
            # This should not occur after the first pass under the paper's invariant.
            raise AssertionError("temporary F_1 and F_2 simultaneously occupied")
        s[-3] = 1
        s[-2] = 0
        cleanup_rewrites += 1
    s[-1] = 0

    # Stage 2b: left-to-right pass with the same rule.
    ltr_windows = ltr_rewrites = 0
    for i in range(0, len(s) - 2):
        ltr_windows += 1
        if s[i : i + 3] == [0, 1, 1]:
            s[i : i + 3] = [1, 0, 0]
            ltr_rewrites += 1

    # Drop F_1/F_0 extension, then return CASLO LSB-first F_2+ digits.
    result = _from_msb(s[:-2])
    if not validate(result):
        raise AssertionError(f"three-pass addition ended noncanonical: {result}")
    if value(result) != value(a) + value(b):
        raise AssertionError("three-pass addition failed value preservation")

    if trace:
        return result, PassTrace(
            stage1_windows=stage1_windows,
            stage1_rewrites=stage1_rewrites,
            cleanup_rewrites=cleanup_rewrites,
            rtl_windows=rtl_windows,
            rtl_rewrites=rtl_rewrites,
            ltr_windows=ltr_windows,
            ltr_rewrites=ltr_rewrites,
        )
    return result
