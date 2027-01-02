# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The driver and the acceptance run, on the register map with the golden model behind it."""
import sys
from pathlib import Path

import numpy as np
import pytest

LAB = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(LAB), str(LAB.parent / "dashboard")]
import accept  # noqa: E402
import fake_core  # noqa: E402
import regs  # noqa: E402

import acceptance  # noqa: E402
import dashboard  # noqa: E402


def test_tune_then_measure_reads_the_tone_where_it_is():
    core, an = fake_core.fake_analyzer(tones=[(1300.0, 0.25)])
    for centre in (1228.8, 1310.0, 1250.0, 1400.0):
        an.tune(centre)
        mhz, db, _ = an.frame(16)
        assert mhz[np.argmax(db)] == pytest.approx(1300.0, abs=0.0751), centre
        assert -13.6 < db.max() < -11.9             # -12.04 dBFS, less up to 1.42 dB between bins
    an.tune(1600.0)
    assert an.frame(16)[1].max() < -90, "the tone is outside the span now"


def test_a_lost_event_shows_as_a_shifted_axis():
    _, an = fake_core.fake_analyzer(tones=[(1300.0, 0.25)], fault="no-event")
    an.tune(1310.0)
    mhz, db, _ = an.frame(16)
    assert an.centre == 1310.0 and mhz[np.argmax(db)] == pytest.approx(1381.2, abs=0.0751)


@pytest.mark.parametrize("centre", [0, 100, 153.5, 2304.1, 3000])
def test_a_span_past_the_zone_is_refused(centre):
    _, an = fake_core.fake_analyzer()
    with pytest.raises(ValueError, match="span"):
        an.tune(centre)


@pytest.mark.parametrize("averages", [0, 3, 100, 131072])
def test_averages_are_powers_of_two(averages):
    _, an = fake_core.fake_analyzer()
    with pytest.raises(ValueError, match="power of two"):
        an.measure(averages)


def test_health_is_sticky_until_a_reset():
    core, an = fake_core.fake_analyzer(tones=[(1300.0, 1.0)])
    an.measure(1)
    core.tones = []
    an.measure(1)
    assert any("OVERFLOW" in x for x in an.health()), "one look later must still show it"
    an.core.reset()
    an.measure(1)
    assert an.health() == []


def test_acceptance_passes_and_saves(tmp_path, capsys):
    assert accept.main(["--fake", "--out", str(tmp_path)]) == 0
    assert "6 of 6 passed" in capsys.readouterr().out
    again = acceptance.judge(acceptance.Capture.load(tmp_path))
    assert all(v.passed for v in again), "the saved folder must judge the same"


@pytest.mark.parametrize("fault,failed", [("iq-swapped", {2, 3}), ("gaps", {6})])
def test_acceptance_fails_for_the_right_reason(fault, failed):
    cap = accept.collect(accept.FakeBench(fault), 0.05)
    assert {v.number for v in acceptance.judge(cap) if not v.passed} == failed


def test_dead_hardware_says_so(monkeypatch, capsys):
    monkeypatch.setattr(regs.Spectrum.wait, "__defaults__", (0.1,))
    _, an = fake_core.fake_analyzer(fault="no-samples")
    with pytest.raises(TimeoutError, match="FRAMES stuck at 0"):
        an.measure(1, timeout_s=0.1)
    assert accept.main(["--fake", "--fault", "no-clock"]) == 1
    assert "no measurement" in capsys.readouterr().out


def test_the_dashboard_takes_it_as_a_source():
    core, an = fake_core.fake_analyzer(tones=[(1300.0, 0.25)])
    d = dashboard.Dashboard(an)
    assert d.step()["fresh"] and d.step()["fresh"], "two runs never give the same words"
    an.measure = lambda averages: an.core.power()       # forget to start a new run
    d.step()
    assert not d.step()["fresh"]
