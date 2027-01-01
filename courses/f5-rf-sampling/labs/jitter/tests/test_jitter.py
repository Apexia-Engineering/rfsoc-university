# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Checks on jitter.py: hand-worked cases first, then DS926's mask, then a simulated sweep."""
import math
import os
import sys
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB / os.environ.get("F5_SRC", "work")))
sys.path.insert(0, str(LAB.parent))
import ds926  # noqa: E402
import jitter as j  # noqa: E402


def test_flat_segment_is_a_rectangle():
    assert j.segment_area(1e5, -130.0, 1e6, -130.0) == pytest.approx(1e-13 * 9e5)


def test_slope_of_minus_one_uses_the_logarithm():
    # -10 dB per decade: every decade holds the same area, a * f1 * ln(10).
    assert j.segment_area(1e5, -100.0, 1e6, -110.0) == pytest.approx(1e-10 * 1e5 * math.log(10))
    assert j.segment_area(1e6, -110.0, 1e7, -120.0) == pytest.approx(1e-10 * 1e5 * math.log(10))


def test_segments_agree_with_brute_force():
    f1, l1, f2, l2 = 2.5e6, -136.0, 10e6, -148.1
    slope = (l2 - l1) / math.log10(f2 / f1)
    steps = 20000
    ratio = (f2 / f1) ** (1 / steps)
    total, f = 0.0, f1
    for _ in range(steps):
        mid, width = f * ratio**0.5, f * (ratio - 1)
        total += 10 ** ((l1 + slope * math.log10(mid / f1)) / 10) * width
        f *= ratio
    assert j.segment_area(f1, l1, f2, l2) == pytest.approx(total, rel=1e-4)


def test_both_sidebands_count():
    assert j.phase_rms([(1e5, -130.0), (1e6, -130.0)]) == pytest.approx(math.sqrt(2 * 1e-13 * 9e5))


def test_jitter_of_one_milliradian():
    assert j.jitter_fs(1e-3, 1e9) == pytest.approx(159.15, abs=0.01)


def test_the_same_jitter_is_more_phase_on_a_faster_carrier():
    assert j.jitter_fs(5e-3, 5e9) == pytest.approx(j.jitter_fs(1e-3, 1e9))


def test_jitter_snr():
    assert j.jitter_snr_db(3.5e9, 100.0) == pytest.approx(53.15, abs=0.01)
    assert j.jitter_snr_db(1e9, 100.0) - j.jitter_snr_db(2e9, 100.0) == pytest.approx(6.02, abs=0.01)


def test_noises_add_as_powers():
    assert j.total_snr_db(59.0, 59.0) == pytest.approx(55.99, abs=0.01)
    assert j.total_snr_db(59.0, 90.0) == pytest.approx(59.0, abs=0.01)


def test_ds926_pll_mask():
    assert j.jitter_fs(j.phase_rms(ds926.PLL_PHASE_NOISE), 1e9) == pytest.approx(105.0, abs=0.5)


def test_sweep_gives_the_jitter_back():
    tj, floor = j.fit_jitter(j.sweep(tj_fs=55.0))
    assert tj == pytest.approx(55.0, abs=3.0)
    # -154 dBFS/Hz over 2457.6 MHz, seen from a tone at -1 dBFS.
    assert floor == pytest.approx(154 - 1 - 10 * math.log10(2457.6e6), abs=0.3)
