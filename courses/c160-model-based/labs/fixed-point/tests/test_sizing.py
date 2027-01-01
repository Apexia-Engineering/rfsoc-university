# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Types from the coefficients, checked with the input that hurts each filter most."""
import os
import sys
from pathlib import Path

import numpy as np
import pytest

LAB = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(LAB / os.environ.get("LAB_SRC", "exercise")), str(LAB)]
import real_data as rd  # noqa: E402
import sizing  # noqa: E402
from fxp import Fmt, fit, shift_round, to_fixed  # noqa: E402

X, H = Fmt(16, 15), Fmt(16, 15)
RNG = np.random.default_rng(160)
FILTERS = [rd.lowpass(), rd.lowpass(31, 0.2), np.array([0.5, 0.5]), np.array([0.5, -0.5]),
           np.array([0.25] * 4), *(RNG.uniform(-0.9, 0.9, n) for n in (3, 8, 40))]


def hurt(h_int):
    """The two inputs that give the largest positive and the largest negative sum."""
    return [np.where((h_int >= 0) == up, X.hi, X.lo) for up in (True, False)]


@pytest.mark.parametrize("h", FILTERS, ids=lambda h: f"{len(h)} taps")
def test_worst_case_gain(h):
    assert sizing.worst_case_gain(h) == pytest.approx(np.abs(h).sum())


@pytest.mark.parametrize("peak,bits", [(0.5, 0), (0.99, 0), (1.0, 1), (1.76, 1), (2.0, 2), (3.99, 2), (16.0, 5)])
def test_integer_bits(peak, bits):
    assert sizing.integer_bits(peak) == bits


@pytest.mark.parametrize("h", FILTERS, ids=lambda h: f"{len(h)} taps")
def test_accumulator_holds_the_worst_input_with_no_bit_to_spare(h):
    h_int, _ = to_fixed(h, H)
    fmt = sizing.accumulator(h_int.tolist(), X, H)
    assert fmt.frac == X.frac + H.frac, "the sum has the fraction bits of its products"
    sums = [int(np.dot(h_int, x)) for x in hurt(h_int)]
    assert all(fmt.lo <= s <= fmt.hi for s in sums), f"{fmt} overflows on {sums}"
    bound = (1 << 15) * int(np.abs(h_int).sum())
    assert bound >= 1 << (fmt.bits - 2), f"{fmt} has a bit no input can reach"


def test_output_type_that_survives_real_data():
    """Keep 16 bits, move the binary point by what integer_bits says, and nothing overflows."""
    h_int, _ = to_fixed(rd.lowpass(), H)
    extra = sizing.integer_bits(sizing.worst_case_gain(h_int / 2**15))
    y = Fmt(16, 15 - extra)
    for name, x in rd.signals().items():
        x_int, _ = to_fixed(x[:400_000], X)
        _, over = fit(shift_round(rd.filter_exact(x_int, h_int), 30 - y.frac, "Convergent"), y)
        assert over == 0, f"{name}: {over} overflows in {y}"


def test_the_tone_sweep_hides_the_problem():
    """The premise of the lab: one input is clean and the other two are not."""
    over = [rd.run(x, "Wrap")[1] for x in rd.signals().values()]
    assert over[0] == 0 and over[1] > 0 and over[2] > 1000


def test_fxp_matches_matlabs_rules():
    v = [5, -5, 7, -7, 6, -6]                     # halves of 2^1: 2.5, -2.5, 3.5, -3.5, 3, -3
    assert shift_round(v, 1, "Floor").tolist() == [2, -3, 3, -4, 3, -3]
    assert shift_round(v, 1, "Nearest").tolist() == [3, -2, 4, -3, 3, -3]
    assert shift_round(v, 1, "Convergent").tolist() == [2, -2, 4, -4, 3, -3]
    assert shift_round(v, 1, "Zero").tolist() == [2, -2, 3, -3, 3, -3]
    assert fit([32768, -32769], X, "Wrap")[0].tolist() == [-32768, 32767]
    assert fit([32768, -32769], X)[0].tolist() == [32767, -32768]
