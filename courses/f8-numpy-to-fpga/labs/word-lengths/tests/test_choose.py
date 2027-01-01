# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F8 module 3: do the formats meet the specification, and can you name an error?"""
from __future__ import annotations

import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

import f8lab

LAB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB))
import fixed  # noqa: E402

mine = f8lab.load(LAB / f8lab.which() / "choose.py", f"choose_{f8lab.which()}")
F = mine.FORMATS


def int_taps() -> np.ndarray:
    return np.floor(fixed.design() * 2.0**F.h_frac + 0.5).astype(np.int64)


def test_error_on_the_normal_scene():
    snr = fixed.snr_db(fixed.scene("normal"), F)
    assert snr >= 80, f"output to error is {snr:.1f} dB on the normal scene; the specification asks for 80"


def test_stopband():
    worst = fixed.stopband_db(F)
    assert worst <= -50, f"the stopband only reaches {worst:.1f} dB with these taps"


def test_nothing_wraps():
    need = fixed.worst_case_bits(int_taps())
    assert F.acc_bits >= need, f"the sum has {F.acc_bits} bits; the worst case needs {need}"
    assert F.overflow == "saturate", "the output can exceed full scale on a loud input; it must not wrap"


def test_cost():
    assert F.h_bits <= 18, f"{F.h_bits}-bit taps do not fit the 18-bit side of a DSP slice"
    assert F.acc_bits <= 40, f"{F.acc_bits} bits in the sum is more than the 40 allowed"
    used = np.abs(int_taps()).max() / 2 ** (F.h_bits - 1)
    assert used > 0.5, f"the largest tap uses only {used:.2f} of its range: give the taps more fractional bits"


def cases() -> list[tuple[str, np.ndarray, np.ndarray]]:
    good = fixed.Formats()
    out = []
    for answer, scene, f in (
        ("rounding", "normal", good),
        ("truncation", "normal", replace(good, rounding="floor")),
        ("saturation", "loud", good),
        ("overflow", "loud", replace(good, acc_bits=32)),
        ("overflow", "loud", replace(good, overflow="wrap")),
    ):
        x = fixed.scene(scene, n=4000, seed=11)
        out.append((answer, fixed.fir_fixed(x, f) * 2**15, fixed.reference(x) * 2**15))
    x = fixed.scene("normal", n=4000, seed=12)
    y, ref = fixed.fir_fixed(x, good) * 2**15, fixed.reference(x) * 2**15
    out.append(("timing", np.r_[0, y[:-1]], ref))
    return out


@pytest.mark.parametrize("answer,got,want", [pytest.param(*c, id=f"{i}-{c[0]}") for i, c in enumerate(cases())])
def test_diagnose(answer, got, want):
    said = mine.diagnose(got, want)
    assert said == answer, f"these errors come from {answer}, not {said}: mean {np.mean(got - want):.2f}, largest {np.abs(got - want).max():.1f} LSB"
