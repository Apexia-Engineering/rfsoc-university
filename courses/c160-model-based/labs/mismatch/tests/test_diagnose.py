# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Every kind of mismatch gets its own name, on signals the exercise has not seen."""
import os
import sys
from pathlib import Path

import numpy as np
import pytest

LAB = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(LAB / os.environ.get("LAB_SRC", "exercise")), str(LAB)]
import cases  # noqa: E402
import diagnose as d  # noqa: E402

SAYS = {
    "same": "identical", "late": "1 sample late", "much later": "37 samples late", "scaled": "scaled by 2",
    "scaled down": "scaled by 0.125", "rounding": "rounding", "conjugate": "conjugate", "swapped": "swapped",
    "skewed": "extra register", "reordered": "another order", "wrapped": "overflow",
}


@pytest.mark.parametrize("seed", [1, 2, 3])
@pytest.mark.parametrize("name", SAYS)
def test_each_fault_is_named(name, seed):
    x = cases.golden(seed)
    assert SAYS[name] in d.diagnose(x, cases.cases(x)[name])


@pytest.mark.parametrize("lag", [0, 1, 2, 11, 64])
def test_lag_survives_a_change_of_scale(lag):
    x = cases.golden(9)
    y = cases.late(x, lag) if lag else x
    assert d.find_lag(x, 0.031 * y) == lag


@pytest.mark.parametrize("gain", [0.5, 2.0, -1.0, 1 / 4096])
def test_gain(gain):
    x = cases.golden(4)
    noise = np.random.default_rng(5).normal(0, 0.01, len(x))
    assert d.find_gain(x, gain * x + noise) == pytest.approx(gain, rel=1e-2, abs=1e-5)


def test_delay_and_scale_together():
    x = cases.golden(8)
    said = d.diagnose(x, 4 * cases.late(x, 5))
    assert "5 samples late" in said and "scaled by 4" in said
