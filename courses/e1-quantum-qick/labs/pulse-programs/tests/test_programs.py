# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""E1 module 4: what comes out of the cable when the programs in this folder run."""
import os
import sys
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("qick", reason="pip install qick")
LAB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB))
sys.path.insert(0, str(LAB / os.environ.get("E1_SRC", ".")))
import play  # noqa: E402
import programs  # noqa: E402
from simboard.chip import ADC_FULL_SCALE, Cable  # noqa: E402
from simboard.qicksim import SimSoc  # noqa: E402

CFG = play.CFG


def test_loopback_arrives_after_the_cable() -> None:
    soc = SimSoc(Cable(delay=0.35, loss_db=6.0))
    t, size = play.trace(soc, programs.Loopback, CFG)
    up, down = play.edges(t, size)
    assert up == pytest.approx(0.35, abs=0.004) and down - up == pytest.approx(0.3, abs=0.004)
    assert np.median(size[size > size.max() / 2]) == pytest.approx(0.5 * ADC_FULL_SCALE * 10 ** -0.3, rel=0.01)


@pytest.mark.parametrize("length, gap", [(0.3, 0.2), (0.15, 0.2), (0.2, 0.05)])
def test_pair_keeps_its_gap(length: float, gap: float) -> None:
    soc = SimSoc(Cable())
    t, size = play.trace(soc, programs.Pair, {**CFG, "length": length, "gap": gap})
    e = play.edges(t, size)
    assert len(e) == 4, f"expected two pulses, so four edges. Found edges at {np.round(e, 3)}"
    assert e[2] - e[1] == pytest.approx(gap, abs=0.005), f"asked for a gap of {gap} us with pulses of {length} us"
    assert e[3] - e[2] == pytest.approx(length, abs=0.005)


def test_gain_sweep() -> None:
    soc = SimSoc(Cable())
    prog = programs.GainSweep(soc, reps=20, final_delay=2.0, cfg=CFG)
    assert [x[0] for x in prog.loops] == ["reps", "gain"], "add_loop() makes the loop"
    gains = prog.get_pulse_param("shaped", "gain", as_array=True)
    assert np.allclose(gains, np.linspace(0, 1, 11), atol=3e-4)
    mean = np.abs(prog.acquire(soc, progress=False)[0][0] @ [1, 1j])
    fit = np.polyfit(gains[2:], mean[2:], 1)
    assert abs(fit[1]) < 0.02 * mean[-1], "the response is a straight line through zero"


def test_shaped_pulse_is_half_as_high_as_a_square_one() -> None:
    soc = SimSoc(Cable(noise=0.0))
    square = play.trace(soc, programs.Loopback, {**CFG, "gain": 1.0})[1].max()
    prog = programs.GainSweep(soc, reps=1, final_delay=2.0, cfg={**CFG, "steps": 2})
    shaped = np.abs(prog.acquire_decimated(soc, rounds=1, progress=False)[0][-1] @ [1, 1j]).max()
    assert shaped / square == pytest.approx(0.5, abs=0.01)
