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
from simboard import judge  # noqa: E402


@pytest.mark.parametrize("fridge", ["A", "B"])
def test_the_chain_finds_the_truth(fridge: str) -> None:
    q, s = tu.FRIDGES[fridge], tu.tune(fridge)
    assert s.cfg["f_qubit"] == pytest.approx(q.f_q, abs=0.1)
    assert s.cfg["f_res"] == pytest.approx(q.f_r + q.chi2 / 2, abs=0.15)
    assert s.cfg["pi"] == pytest.approx(ex.pi_gain(q), rel=0.02)
    d = judge.fit_decay(s.data["t1"]["x"], s.data["t1"]["y"])
    assert d.t1 == pytest.approx(q.t1, abs=4 * d.t1_err) and d.t1_err < 0.06 * q.t1
    assert s.said["t1"] == [] and s.said["rabi again"] == []


@pytest.mark.parametrize("relax, detune, span, step, word", [
    (30.0, 0.0, 310.0, "t1", "floor"), (300.0, 8.0, 310.0, "readout", "both states"), (300.0, 0.0, 40.0, "t1", "slope")])
def test_each_mistake_is_noticed(relax: float, detune: float, span: float, step: str, word: str) -> None:
    """The second half of the chain, with the two frequencies given, to save time."""
    q = tu.FRIDGES["A"]
    s = tu.Session(tu.SimSoc(q), relax)
    s.cfg.update(f_res=q.f_r + q.chi2 / 2, f_qubit=q.f_q + detune)
    s.rabi()
    s.readout()
    if step == "t1":
        s.t1(span)
    assert any(word in line for line in s.said[step])


def test_an_auto_delay_reports_pulse_plus_wait() -> None:
    """get_time_param() on a delay_auto() gives the whole step of the time line, not the number you passed."""
    prog = tu.Experiment(tu.SimSoc(tu.FRIDGES["A"]), reps=1, final_delay=1.0, cfg={**tu.DEFAULTS, "wait": 0.5})
    assert prog.get_time_param("wait", "t") == pytest.approx(0.58, abs=0.005)


def test_program_and_hand_written_shots_agree() -> None:
    q = tu.FRIDGES["A"]
    _, by_qick = tu.Session(tu.SimSoc(q)).run(4000, f_res=q.f_r + q.chi2 / 2, g_qubit=ex.pi_gain(q))
    by_hand = ex.points(ex.Bench(q), [ex.shot(q, ex.pi_gain(q))], 4000)[0]
    assert np.abs(by_qick - by_hand) < 0.5
