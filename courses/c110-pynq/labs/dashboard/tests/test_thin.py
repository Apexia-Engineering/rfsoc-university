# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""What thinning must keep. C110_SRC picks starter/ or solution/."""
import os
import sys
from pathlib import Path

import numpy as np
import pytest

LAB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB / os.environ.get("C110_SRC", "starter")))
import thin  # noqa: E402

X = np.linspace(1075.2, 1382.4, 4096, endpoint=False)


@pytest.mark.parametrize("bin_", [0, 1, 2, 3, 1949, 3046, 4095])
def test_a_one_bin_line_survives_with_its_level_and_frequency(bin_):
    y = np.full(4096, -105.0)
    y[bin_] = -12.04
    x2, y2 = thin.thin_peak(X, y, 1024)
    assert y2.max() == -12.04
    assert x2[int(np.argmax(y2))] == X[bin_]


@pytest.mark.parametrize("n,columns", [(4096, 1024), (4096, 1000), (4097, 1024), (5000, 999), (1229, 800), (7, 3)])
def test_size_order_and_no_bin_left_out(n, columns):
    rng = np.random.default_rng(n)
    x, y = np.arange(n, dtype=float), rng.normal(size=n)
    x2, y2 = thin.thin_peak(x, y, columns)
    assert len(x2) == len(y2) <= columns
    assert len(x2) > columns // 2 - 1, "that is more thinning than the screen needs"
    assert np.all(np.diff(x2) > 0), "points must stay in order"
    assert np.array_equal(y[x2.astype(int)], y2), "each level belongs to its own frequency"
    k = -(-n // columns)
    assert np.array_equal(y2, [y[i:i + k].max() for i in range(0, n, k)])


def test_short_records_pass_through():
    x2, y2 = thin.thin_peak(X[:100], np.arange(100.0), 1024)
    assert np.array_equal(x2, X[:100]) and np.array_equal(y2, np.arange(100.0))


def test_zero_power_bins_lose_but_do_not_crash():
    y = np.full(64, -np.inf)
    y[5] = -90
    _, y2 = thin.thin_peak(np.arange(64), y, 16)
    assert y2[1] == -90 and np.isneginf(y2[0])
