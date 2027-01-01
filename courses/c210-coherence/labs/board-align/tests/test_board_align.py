# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The analysis, on simulated captures whose delays are known."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import board_align as b  # noqa: E402


def test_tones_are_on_odd_bins_and_away_from_the_blind_ones():
    k = b.tone_bins()
    assert np.all(k % 2 == 1)
    step = b.N / 16
    assert np.min(np.abs(k / step - np.rint(k / step))) * step > 200


def test_waveform_repeats_and_fits():
    x = b.waveform()
    assert x.dtype == np.int16 and np.abs(x).max() == 16000
    spec = np.abs(np.fft.rfft(x))
    assert set(np.argsort(spec)[-len(b.TONES):]) == set(b.tone_bins())


@pytest.fixture(scope="module")
def runs():
    out = []
    for swapped in (False, True):
        s = b.Simulated(swapped)
        out.append(b.analyse([s.capture() for _ in range(12)]))
    return out


def test_delay_phase_and_scatter(runs):
    r = runs[0]
    assert r["delay_ps"] == pytest.approx(-28.0, abs=0.1)
    want = 360 * r["f_mid"] * 28e-6
    assert r["phase_deg"] == pytest.approx((want + 180) % 360 - 180, abs=0.05)
    assert 0.7 * r["limit_deg"] < r["scatter_deg"] < 1.6 * r["limit_deg"]


def test_swap_separates_cables_from_channels(runs):
    chan, cable = b.solve(*runs)
    f = b.tone_bins() * b.FS / b.N
    for z, want in ((chan, -37.0), (cable, 9.0)):
        slope = np.polyfit(f, np.unwrap(np.angle(z)), 1)[0]
        assert -slope / (2 * np.pi) * 1e6 == pytest.approx(want, abs=0.1)


def test_one_channel_read_twice_is_refused():
    y = b.Simulated().capture()
    y[2] = y[0]
    with pytest.raises(ValueError, match="same samples"):
        b.analyse([y])
