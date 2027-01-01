# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""E1 module 5: the chain finds what was put into the fridges, and says so when it cannot."""
import sys
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("qick", reason="pip install qick")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import tune_up as tu  # noqa: E402
from simboard import experiments as ex  # noqa: E402


@pytest.mark.parametrize("fridge", ["A", "B"])
def test_the_chain_finds_the_truth(fridge: str) -> None:
    q, s = tu.FRIDGES[fridge], tu.tune(fridge)
    assert s.cfg["f_qubit"] == pytest.approx(q.f_q, abs=0.1)
    assert s.cfg["f_res"] == pytest.approx(q.f_r + q.chi2 / 2, abs=0.15)
    assert s.cfg["pi"] == pytest.approx(ex.pi_gain(q), rel=0.02)
    d = s.t1()
    assert d.t1 == pytest.approx(q.t1, abs=4 * d.t1_err) and d.t1_err < 0.06 * q.t1
    assert s.said["t1"] == [] and s.said["rabi again"] == []


@pytest.mark.parametrize("change, step, word", [
    ({"relax": 30.0}, "t1", "floor"), ({"detune": 8.0}, "readout", "both states"), ({"span": 40.0}, "t1", "slope")])
def test_each_mistake_is_noticed(change: dict, step: str, word: str) -> None:
    assert any(word in line for line in tu.tune("A", **change).said[step])


def test_an_auto_delay_reports_pulse_plus_wait() -> None:
    """get_time_param() on a delay_auto() gives the whole step of the time line, not the number you passed."""
    prog = tu.Experiment(tu.SimSoc(tu.FRIDGES["A"]), reps=1, final_delay=1.0, cfg={**tu.DEFAULTS, "wait": 0.5})
    assert prog.get_time_param("wait", "t") == pytest.approx(0.58, abs=0.005)


def test_program_and_hand_written_shots_agree() -> None:
    q = tu.FRIDGES["A"]
    _, by_qick = tu.Session(tu.SimSoc(q)).run(4000, f_res=q.f_r + q.chi2 / 2, g_qubit=ex.pi_gain(q))
    by_hand = ex.points(ex.Bench(q), [ex.shot(q, ex.pi_gain(q))], 4000)[0]
    assert np.abs(by_qick - by_hand) < 0.5
