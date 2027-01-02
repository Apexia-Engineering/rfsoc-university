# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
import os
import sys
from pathlib import Path

import numpy as np
import pytest

LAB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB / os.environ.get("C250_SRC", "work")))
import power  # noqa: E402


def test_resonance_is_amds_example():
    """UG583 works this one: 0.01 uF, 0.9 nH alone gives 53 MHz, and 0.8 nH of mounting brings it to 38 MHz."""
    assert power.resonance_hz(0.01e-6, 0.9e-9) == pytest.approx(53.05e6, rel=0.001)
    assert power.resonance_hz(0.01e-6, 1.7e-9) == pytest.approx(38.6e6, rel=0.001)


def test_capacitor_at_resonance_is_its_esr():
    f = power.resonance_hz(1e-6, 1e-9)
    assert abs(power.capacitor(f, 1e-6, 5e-3, 1e-9)) == pytest.approx(5e-3, rel=1e-6)


def test_capacitor_far_above_resonance_is_an_inductor():
    assert power.capacitor(1e9, 1e-6, 0.0, 1e-9).imag == pytest.approx(6.283, rel=0.001)


def test_parallel():
    assert power.parallel(2.0, 2.0) == pytest.approx(1.0)
    assert abs(power.parallel(1j, -1.001j)) > 900          # two reactances that cancel: the peak


def test_target():
    assert power.target_ohms(0.25e-3, 0.01) == pytest.approx(0.025)


def test_adding_small_capacitors_makes_one_frequency_worse():
    f = np.geomspace(1e6, 1e9, 2001)
    without, with_ = (np.abs(power.network(f, s)) for s in (False, True))
    k = int(np.argmax(with_ / without))
    assert with_[k] > 2 * without[k] and 30e6 < f[k] < 80e6
    assert with_[-1] < without[-1]                         # and the top end better


def test_order():
    ok = power.LOGS["sequencer, as designed"]
    assert power.check_order(ok) == []
    assert any("ADC_AVCC is up before ADC_AVCCAUX" in p for p in power.check_order({"ADC_AVCC": 1, "ADC_AVCCAUX": 2}))
    assert any("ADC_AVCC" in p for p in power.check_order(power.LOGS["bench supply, all at once"]))
    late = power.check_order(dict(ok, **{"RF input": 0}))
    assert len(late) == 2 and all("RF input" in p for p in late)
    assert any("recommended" in p for p in power.check_order({"VCCINT": 5, "VCCBRAM": 1}))


def test_each_rule_on_its_own():
    """Break one step of a good log at a time. Exactly the rule for that step must speak."""
    ok = power.LOGS["sequencer, as designed"]
    for change, words in (({"RF clock": 4}, "RF clock"), ({"VCCAUX": 1}, "VCCAUX is up before VCCBRAM"), ({"VCCO": 4}, "VCCO is up before VCCAUX"),
                          ({"RF input": 6}, "RF input is up before ADC_AVCC:")):
        found = power.check_order(dict(ok, **change))
        assert len(found) == 1 and words in found[0], f"{change}: {found}"
