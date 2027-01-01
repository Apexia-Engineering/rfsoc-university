# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""220 module 4: the two-way equations, the link model and the DDMTD."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import two_way as tw  # noqa: E402


def test_symmetric_link_is_exact():
    off, d = tw.solve(*tw.exchange(37.5e-9, 5e-6, 5e-6, 0.25, 0))
    assert off == pytest.approx(37.5e-9, abs=1e-15)
    assert d == pytest.approx(5e-6, abs=1e-15)


@pytest.mark.parametrize("extra", [1e-9, -4e-9, 100e-9])
def test_asymmetry_costs_half_its_size(extra):
    off, _ = tw.solve(*tw.exchange(0, 5e-6 + extra, 5e-6, 0.25, 0))
    assert off == pytest.approx(extra / 2, abs=1e-15)


@pytest.mark.parametrize("km", [0.1, 1, 10])
def test_link_model_removes_it(km):
    a, b = tw.fibre(km * 1e3, tw.N_1550), tw.fibre(km * 1e3, tw.N_1310)
    t = tw.exchange(-3e-7, a + 212e-9, b + 205e-9, 0.1, 0)
    assert abs(tw.solve(*t)[0] + 3e-7) > 3.4e-9
    off, there = tw.solve_wr(*t, tw.N_1550 / tw.N_1310 - 1, 212e-9, 205e-9)
    assert off == pytest.approx(-3e-7, abs=1e-15)
    assert there == pytest.approx(a + 212e-9, abs=1e-15)


def test_ten_km_of_fibre():
    """The difference between the two colours over 10 km is 20 ns, so plain PTP would be 10 ns out."""
    assert tw.fibre(1e4, tw.N_1550) - tw.fibre(1e4, tw.N_1310) == pytest.approx(20.0e-9, rel=0.01)


@pytest.mark.parametrize("ps", [-2500, -300, 0, 1, 100, 1234, 3999, 7000])
@pytest.mark.parametrize("jitter", [0.0, 5e-12])
def test_ddmtd(ps, jitter):
    assert tw.ddmtd(ps * 1e-12, jitter=jitter, seed=5) == pytest.approx(ps * 1e-12, abs=0.5e-12 if not jitter else 4e-12)


def test_comparison_table():
    rows = {name: (mean, sd) for name, mean, sd in tw.compare(10, 1e-6, 200, 1)}
    assert rows["software timestamps"][1] > 1e-6
    assert 1e-9 < rows["hardware timestamps, 8 ns"][1] < 4e-9
    assert rows["plus phase (2 ps)"][1] < 5e-12 and abs(rows["plus phase (2 ps)"][0]) > 1e-8
    assert abs(rows["plus link model"][0]) < 1e-12 * np.sqrt(200)
