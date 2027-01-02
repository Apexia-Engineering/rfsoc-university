# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import shielding as sh  # noqa: E402

BOX = (0.300, 0.120, 0.300, 0.100, 0.005)          # the paper's first enclosure


def test_slot_rule():
    assert sh.slot_rule_db(0.15, 1e9) == pytest.approx(0.0, abs=0.01)           # half a wavelength
    assert sh.slot_rule_db(0.015, 1e9) == pytest.approx(20.0, abs=0.01)
    assert sh.slot_rule_db(0.015, 1e9) - sh.slot_rule_db(0.015, 1e9, 10) == pytest.approx(10.0)


def test_tube_far_below_cutoff():
    assert sh.tube_db(1e-3, 1e-3, 1e6) == pytest.approx(27.3, abs=0.05)
    assert sh.tube_db(1e-3, 1e-3, 1e6, True) == pytest.approx(32.0, abs=0.05)
    assert sh.tube_db(10e-3, 30e-3, 6e9) == 0.0                                 # 30 mm is open above 5 GHz


def test_box_resonance():
    assert sh.box_resonance_hz(0.300, 0.120, 0.300) == pytest.approx(707e6, rel=0.001)


def test_model_shows_what_the_paper_reports():
    """Robinson et al.: shielding falls with frequency, goes negative near 700 MHz, recovers beyond."""
    f = np.arange(100e6, 1000e6, 2e6)
    se = sh.box_shielding(f, *BOX)
    low = f < 500e6
    assert np.all(np.diff(se[low]) < 0)
    assert 660e6 < f[se.argmin()] < 720e6 and se.min() < 0
    assert se[-1] > se.min() + 10


def test_shielding_improves_away_from_the_slot():
    a, b, c = (float(sh.box_shielding(300e6, *BOX, p=p)) for p in (0.075, 0.15, 0.225))
    assert a < b < c


def test_bigger_box_resonates_lower():
    """The paper measured 440 MHz for the 483 mm box and nothing below 1 GHz for the small one."""
    f = np.arange(200e6, 700e6, 1e6)
    se = sh.box_shielding(f, 0.483, 0.120, 0.483, 0.100, 0.005)
    assert f[se.argmin()] == pytest.approx(440e6, rel=0.02)
    f = np.arange(100e6, 1000e6, 2e6)
    assert sh.box_shielding(f, 0.222, 0.055, 0.146, 0.100, 0.005, t=2.5e-3).min() > 0


def test_loss_tames_the_resonance():
    f = np.arange(600e6, 800e6, 1e6)
    assert sh.box_shielding(f, *BOX, loss=0.05).min() > sh.box_shielding(f, *BOX).min() + 10
