# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F8 module 2: does your golden model do exactly the integer arithmetic the hardware does?

Every expected value here comes from plain Python integers, which never wrap and
never round, so the check does not share NumPy's habits with the model.
"""
from __future__ import annotations

import sys
from fractions import Fraction
from math import floor
from pathlib import Path

import numpy as np

import f8lab

LAB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB))
import formats as f  # noqa: E402

model = f8lab.load(LAB / f8lab.which() / "golden.py", f"golden_{f8lab.which()}")
X = f8lab.read_hex(f8lab.VECTORS / "x.hex", 16)
H = f8lab.read_hex(f8lab.VECTORS / "h.hex", 16)
Y = f8lab.read_hex(f8lab.VECTORS / "y.hex", 16)


def exact_sums(x: list[int], h: list[int]) -> list[int]:
    return [sum(h[k] * x[n - k] for k in range(len(h)) if n >= k) for n in range(len(x))]


def report(got, want, what: str) -> None:
    got = [int(v) for v in got]
    assert len(got) == len(want), f"{what}: {len(got)} values, expected {len(want)}"
    bad = [n for n in range(len(want)) if got[n] != want[n]]
    if bad:
        n = bad[0]
        raise AssertionError(
            f"{what}: {len(bad)} of {len(want)} values differ. First at index {n}: "
            f"got {got[n]}, expected {want[n]} (off by {got[n] - want[n]})"
        )


def test_accumulate_is_exact():
    x, h = np.array(X, dtype=np.int16), np.array(H, dtype=np.int16)
    report(model.accumulate(x, h), exact_sums(X, H), "accumulate with int16 inputs")


def test_round_shift_halves_go_up():
    values = [v * 65536 + d for v in range(-9, 10) for d in (-1, 0, 1)]
    want = [floor(Fraction(v, 2**17) + Fraction(1, 2)) for v in values]
    got = model.round_shift(np.array(values, dtype=np.int64), 17)
    assert np.asarray(got).dtype.kind == "i", f"round_shift returned {np.asarray(got).dtype}, not an integer type"
    report(got, want, "round_shift")


def test_saturate_clamps():
    values = [0, 32767, 32768, 40000, -32768, -32769, -40000, 2**20]
    want = [max(-32768, min(32767, v)) for v in values]
    report(model.saturate(np.array(values, dtype=np.int64), 16), want, "saturate to 16 bits")
    report(model.saturate(np.array(values, dtype=np.int64), 12), [max(-2048, min(2047, v)) for v in values], "saturate to 12 bits")


def test_matches_the_frozen_vectors():
    x, h = np.array(X, dtype=np.int16), np.array(H, dtype=np.int16)
    report(model.fir_golden(x, h), Y, "the whole filter on vectors/")


def test_accumulator_width_is_enough_and_not_too_much():
    worst = sum(abs(v) for v in H) * 2**15
    assert worst < 2 ** (f.ACC_BITS - 1), "ACC_BITS is too small for the worst case"
    assert worst >= 2 ** (f.ACC_BITS - 2), "ACC_BITS is wider than the worst case needs"
