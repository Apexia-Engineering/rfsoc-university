# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Checks on specs.py: first the arithmetic, then the prediction against a measured model."""
import os
import sys
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB / os.environ.get("F5_SRC", "work")))
sys.path.insert(0, str(LAB.parent))
import ds926  # noqa: E402
import specs  # noqa: E402


def test_noise_fills_the_bandwidth():
    assert specs.noise_dbfs(-154.0, 1.0) == pytest.approx(-154.0)
    assert specs.noise_dbfs(-154.0, 2.5e9) == pytest.approx(-60.02, abs=0.01)


def test_snr_counts_the_tone_level():
    assert specs.snr_db(0.0, -151.0, 2.5e9) == pytest.approx(57.02, abs=0.01)
    assert specs.snr_db(-1.0, -151.0, 2.5e9) == pytest.approx(56.02, abs=0.01)


def test_sinad_adds_powers_not_decibels():
    assert specs.sinad_db(52.0, -60.0) == pytest.approx(51.36, abs=0.01)   # the 101 module 8 example
    assert specs.sinad_db(60.0, -60.0) == pytest.approx(56.99, abs=0.01)   # two equal powers: 3 dB
    assert specs.sinad_db(56.0) == pytest.approx(56.0)                     # no harmonics, nothing lost


def test_enob_of_ideal_converters():
    for bits in (8, 12, 14):
        assert specs.enob(6.02 * bits + 1.76) == pytest.approx(bits)


def test_the_lesson_example_at_3500_mhz():
    snr, sinad, bits = specs.predict(3500, ds926.NSD_EXTERNAL_CLOCK)
    assert snr == pytest.approx(56.02, abs=0.01)
    assert sinad == pytest.approx(54.16, abs=0.01)
    assert bits == pytest.approx(8.70, abs=0.01)


def test_enob_falls_with_frequency():
    bits = [specs.predict(f, ds926.NSD_EXTERNAL_CLOCK)[2] for f in sorted(ds926.NSD_EXTERNAL_CLOCK)]
    assert bits[0] == max(bits) and bits[-1] == min(bits)


def test_prediction_matches_a_measured_model():
    # One jitter value, 51 fs, explains DS926's noise at 3.5 GHz. See module 4.
    snr, sinad, bits = specs.predict(3500, ds926.NSD_EXTERNAL_CLOCK)
    r = specs.measure_model(3500)
    assert r.tone_dbfs == pytest.approx(-1.0, abs=0.1)
    assert r.nsd == pytest.approx(ds926.NSD_EXTERNAL_CLOCK[3500], abs=0.3)
    assert r.snr == pytest.approx(snr, abs=0.3)
    assert r.sinad == pytest.approx(sinad, abs=0.3)
    assert r.enob == pytest.approx(bits, abs=0.06)
