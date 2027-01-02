# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The correlator on a simulated bench: known cables in, delays out, and each fault the lesson shows."""
import sys
from pathlib import Path

import numpy as np
import pytest

LAB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB))
import two_input as t  # noqa: E402


def run(captures=60, pair="ab", bits=4, **bench):
    r = t.correlate(t.Simulated(pair=pair, **bench), pair, captures, bits)
    return r, t.analyse(r)


@pytest.mark.parametrize("mm", [0.0, 100.0, -230.0])
def test_delay_is_the_cable(mm):
    _, a = run(extra_mm=mm)
    assert 1e12 * a["tau"] == pytest.approx(1e9 * mm / (0.70 * t.C) + 4, abs=1.0)       # 4 ps of skew in the model
    assert abs(a["zero_deg"]) < 1 and a["residual_deg"] < 1
    # 4 bits leave about 98.7 %. With no delay at all the two inputs round alike, and more survives.
    assert 0.983 < a["mean_rho"] < 0.9985


def test_more_bits_give_back_the_rest():
    assert run(bits=8)[1]["mean_rho"] > 0.999


def test_inverted_input_shows_at_zero_hertz():
    _, a = run(pair="ad", extra_mm=100.0)
    assert abs(abs(a["zero_deg"]) - 180) < 1
    assert 1e12 * a["tau"] == pytest.approx(476.5 + 11, abs=1.0), "an inverted input must not change the delay"


def test_terminated_inputs_share_only_the_clock():
    r, a = run(source_dbm_hz=-300.0, captures=100)
    quiet = ~a["spur"]
    assert np.abs(a["rho"][quiet]).mean() < 1.2 / np.sqrt(r["frames"])
    assert np.abs(a["rho"][a["spur"]]).max() > 0.4


def test_bare_source_is_mostly_receiver_noise():
    _, a = run(source_dbm_hz=-162.5, extra_mm=100.0, captures=150)
    assert 0.07 < a["mean_rho"] < 0.13


def test_second_zone_cancels_the_correlation():
    """A delay of one and a half samples: what folds in from zone 2 cancels zone 1 where both are strong."""
    mm = 1.5 / t.FS * 0.70 * t.C * 1e3
    _, a = run(extra_mm=mm, lowpass=False)
    f = np.arange(t.NFFT // 2) * t.FS / t.NFFT
    both = (f > 1300e6) & (f < 1490e6)
    assert np.abs(a["rho"][both]).mean() < 0.15
    _, good = run(extra_mm=mm)
    assert np.abs(good["rho"][both]).mean() > 0.97


def test_player_noise_fits_the_memory():
    x = t.player_noise(8192)
    assert len(x) == 8192 and np.abs(x).max() == pytest.approx(1)
    s = np.abs(np.fft.rfft(x))
    assert s[:200].max() < 1e-9 * s.max(), "nothing below 97 MHz"
