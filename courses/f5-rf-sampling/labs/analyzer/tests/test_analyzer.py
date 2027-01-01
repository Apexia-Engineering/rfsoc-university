# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Checks on the virtual analyzer: each setting does what module 9 says it does."""
import math
import sys
from pathlib import Path

import numpy as np
import pytest

LAB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB))
import analyzer as a  # noqa: E402

QUIET = 2397.7


def test_ten_times_less_rbw_is_ten_db_less_noise_and_the_tone_stays():
    wide, narrow = a.Analyzer(rbw_khz=30), a.Analyzer(rbw_khz=3)
    assert wide.marker(QUIET) - narrow.marker(QUIET) == pytest.approx(10, abs=0.3)
    assert wide.marker(2400.0) == pytest.approx(narrow.marker(2400.0), abs=0.05)


def test_noise_reads_its_density_plus_the_noise_bandwidth():
    sa = a.Analyzer(rbw_khz=30)
    expected = sa.noise_dbm_hz() + 10 * math.log10(30e3 * 1.0645)
    assert sa.marker(QUIET) == pytest.approx(expected, abs=0.2)


def test_attenuation_raises_the_instruments_own_lines():
    t = a.attenuator_test(rbw_khz=3)
    step = lambda name: [y - x for x, y in zip(t[name], t[name][1:])]
    assert step("noise, no line") == pytest.approx([10, 10, 10], abs=0.3)
    assert step("line at 2396.7") == pytest.approx([10, 10, 10], abs=0.3)   # a residual
    assert step("tone 1") == pytest.approx([0, 0, 0], abs=0.05)
    assert step("line at 2404.5")[0] == pytest.approx(0, abs=0.1)           # the device's own


def test_the_best_reading_is_not_the_true_one():
    # The device's IM3 is -75 dBm. At 10 dB the analyzer's own IM3 partly cancels it.
    t = a.attenuator_test(rbw_khz=3)["IM3, low side"]
    assert t[0] > -65
    assert min(t) == t[1] < -80
    assert t[2] == pytest.approx(-75, abs=0.7)


def test_analyzer_im3_falls_thirty_db_at_the_mixer_for_ten_db_of_attenuation():
    def own(atten):
        sa = a.Analyzer(atten_db=atten)
        return sa.lines()[len(a.TONES) + len(a.DUT_SPURS)][1]
    assert own(0) == pytest.approx(3 * -10 - 2 * 15)
    assert own(10) - own(0) == pytest.approx(-20)           # 30 dB at the mixer, 10 dB given back


def test_detectors_disagree_by_known_amounts():
    sa = a.Analyzer()
    p = sa.sweep(10, np.full(4000, QUIET))
    rms = a.detect(p, "RMS detector")
    assert a.detect(p, "log (video) average") - rms == pytest.approx(-2.51, abs=0.1)
    assert a.detect(p, "peak detector") - rms == pytest.approx(4.3, abs=0.3)
    assert a.detect(p, "sample detector") == pytest.approx(rms, abs=0.2)


def test_preamp_lowers_the_noise_and_the_overload_point():
    off, on = a.Analyzer(), a.Analyzer(preamp=True)
    assert on.noise_dbm_hz() < off.noise_dbm_hz() - 10
    assert on.marker(2399.0) > off.marker(2399.0) + 30


def test_cli(capsys):
    assert a.main(["--attenuator-test", "--rbw", "3"]) == 0
    assert "IM3, low side" in capsys.readouterr().out
