# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The whole analysis on a simulated ZCU208 whose errors are known."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import board_align as b  # noqa: E402


def test_the_comb_fits_both_boards():
    for n in (4096, 2048):                                # ZCU208 and ZCU216 memories
        x, f, k = b.comb(n, 500.0)
        assert max(np.abs(x.real).max(), np.abs(x.imag).max()) == pytest.approx(16000)
        assert np.all(k % 2 == 1) and np.abs(f - b.FC).min() > 10 and np.abs(f - b.FC).max() < 165
        spec = np.abs(np.fft.fft(x))
        assert set(np.argsort(spec)[-len(k):]) == set(k % n)


@pytest.fixture(scope="module")
def runs():
    return [b.measure(b.Simulated(s), 12) for s in (False, True)]


def test_scatter_is_near_the_noise_limit(runs):
    r = runs[0]
    assert np.all(r["scatter"][1:] < 3 * r["limit"][1:]) and np.all(r["scatter"][1:] > 0.5 * r["limit"][1:])


def test_moving_the_leads_separates_adc_and_wiring(runs):
    chan, wire = b.separate(*runs)
    s = b.Simulated()
    for z, truth in ((chan, s.chan[0]), (wire, s.wire[0])):
        for i in range(8):
            delay = b.aligner.describe(runs[0]["f"], z[i], b.FC)[3] * 1e6
            assert delay == pytest.approx(truth[i] - truth[0], abs=0.15)


def test_correction_holds_on_a_new_capture(runs):
    deg, db = b.apply(runs[0], b.Simulated())
    assert deg < 0.1 and db < 0.02


def test_channels_without_a_cable_are_left_out():
    s = b.Simulated(connected=4)
    r = b.measure(s, 6)
    assert r["names"] == s.names[:4] and r["missing"] == s.names[4:]
    deg, db = b.apply(r, s)
    assert deg < 0.1 and db < 0.02
    truth = s.chan[0][:4].copy()
    s.move_leads()
    chan, _ = b.separate(r, b.measure(s, 6, r["live"]))
    got = [b.aligner.describe(r["f"], z, b.FC)[3] * 1e6 for z in chan]
    assert got == pytest.approx(list(truth - truth[0]), abs=0.2)


def test_a_board_without_cables_is_refused():
    with pytest.raises(ValueError, match="Two are needed"):
        b.measure(b.Simulated(connected=1), 1)


def test_the_level_report_warns_near_clipping(capsys):
    r = b.measure(b.Simulated(), 2)
    b.report(r)
    assert "TOO HIGH" not in capsys.readouterr().out
    r["peak"] = np.full(8, 0.49)
    b.report(r)
    assert "TOO HIGH" in capsys.readouterr().out


def test_saved_runs_solve_like_fresh_ones(runs, tmp_path):
    for i, r in enumerate(runs):
        b.save(r, tmp_path / f"{i}.json")
    chan, _ = b.separate(*(b.load(tmp_path / f"{i}.json") for i in range(2)))
    assert np.allclose(chan, b.separate(*runs)[0])


def test_one_channel_read_twice_is_refused():
    s = b.Simulated()
    once = s.capture()
    once[5] = once[0]
    s.capture = lambda: once
    with pytest.raises(ValueError, match="same samples"):
        b.measure(s, 1)


def test_separate_works_in_one_session():
    s = b.Simulated()
    first = b.measure(s, 6)
    truth = s.chan[0].copy()
    s.move_leads()
    chan, _ = b.separate(first, b.measure(s, 6))
    got = [b.aligner.describe(first["f"], z, b.FC)[3] * 1e6 for z in chan]
    assert got == pytest.approx(list(truth - truth[0]), abs=0.2)
