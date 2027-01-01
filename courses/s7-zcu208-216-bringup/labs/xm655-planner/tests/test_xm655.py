# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The planner against the connector figures and balun data in UG1390, UG1410 and DS926."""
import math
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import xm655  # noqa: E402

# Every channel of the two connector figures, typed in by hand, not computed.
FIGURES = {
    "JHC1": [("DAC", 228, 0), ("DAC", 228, 2), ("DAC", 229, 0), ("DAC", 229, 2)],
    "JHC2": [("DAC", 228, 1), ("DAC", 228, 3), ("DAC", 229, 1), ("DAC", 229, 3)],
    "JHC3": [("DAC", 230, 0), ("DAC", 230, 2), ("DAC", 231, 0), ("DAC", 231, 2)],
    "JHC4": [("DAC", 230, 1), ("DAC", 230, 3), ("DAC", 231, 1), ("DAC", 231, 3)],
    "JHC5": [("ADC", 224, 0), ("ADC", 224, 2), ("ADC", 225, 0), ("ADC", 225, 2)],
    "JHC6": [("ADC", 224, 1), ("ADC", 224, 3), ("ADC", 225, 1), ("ADC", 225, 3)],
    "JHC7": [("ADC", 226, 0), ("ADC", 226, 2), ("ADC", 227, 0), ("ADC", 227, 2)],
    "JHC8": [("ADC", 226, 1), ("ADC", 226, 3), ("ADC", 227, 1), ("ADC", 227, 3)],
}


@pytest.mark.parametrize("pad", FIGURES)
def test_every_pad_matches_the_figures(pad):
    for i, (kind, tile, ch) in enumerate(FIGURES[pad]):
        assert xm655.jhc(kind, tile, ch, "zcu216") == (pad, i + 1)


def test_the_zcu208_uses_half_the_pads():
    used = {xm655.jhc(k, t, c, "zcu208")[0] for k in ("DAC", "ADC") for t in xm655.TILES[k] for c in (0, 2)}
    assert used == {"JHC1", "JHC3", "JHC5", "JHC7"}
    with pytest.raises(ValueError, match="not connected"):
        xm655.jhc("ADC", 224, 1, "zcu208")


def test_wrong_tile_is_refused():
    with pytest.raises(ValueError, match="no ADC tile 228"):
        xm655.jhc("ADC", 228, 0, "zcu216")


@pytest.mark.parametrize("f,names", [(200, {"low"}), (2400, {"low", "mid"}), (3500, {"mid", "high"}),
                                     (4900, {"high", "top"}), (5950, {"top"})])
def test_circuits_offered(f, names):
    assert {c.name for c, _, _ in xm655.suits(f)} == names


def test_label_and_data_sheet_disagree_where_the_lesson_says():
    at = {f: {c.name: (label, spec) for c, label, spec in xm655.suits(f)} for f in (1200, 3500)}
    assert at[1200]["mid"] == (True, False) and at[1200]["low"] == (False, True)
    assert at[3500]["mid"] == (True, False) and at[3500]["high"] == (False, True)


def test_dac_full_scale_scales_with_current():
    assert xm655.dac_full_scale_dbm(40.5) == pytest.approx(6.5)
    assert xm655.dac_full_scale_dbm(20) == pytest.approx(0.37, abs=0.01)
    assert xm655.dac_full_scale_dbm(20) - xm655.dac_full_scale_dbm(10) == pytest.approx(6.02, abs=0.01)


def test_sinc_droop():
    assert xm655.sinc_db(1000, 4915.2) == pytest.approx(-0.60, abs=0.01)
    assert xm655.sinc_db(2457.6, 4915.2) == pytest.approx(-3.92, abs=0.01)      # the textbook value at fs/2


def test_direct_loopback_budget():
    best, worst, steps = xm655.budget(1000, math.sqrt(2) * 0.5)
    assert best == worst == pytest.approx(0.37 - 3.01 - 0.60 - 0.5 - 1.0, abs=0.02)
    assert best == pytest.approx(sum(s[1] for s in steps))


def test_budget_is_close_to_amds_own_measurement():
    # AMD's quick start screenshots read -1.54 dBFS (ZCU208) and -1.80 dBFS (ZCU216) at 200 MHz.
    best, _, _ = xm655.budget(200, 1.0, fs_msps=7864.32, circuits=("low", "low"))
    assert best == pytest.approx(-1.67, abs=1.5)


def test_baluns_only_ever_lower_the_level():
    direct, _, _ = xm655.budget(1000, 0.5)
    best, worst, _ = xm655.budget(1000, 0.5, circuits=("low", "low"))
    assert worst < best < direct
    assert best == pytest.approx(direct - 1.6)
    assert worst == pytest.approx(direct - 7.6)


def test_command_line(capsys):
    assert xm655.main(["--channel", "ADC", "226", "2"]) == 0
    assert "pad JHC7, pair 2" in capsys.readouterr().out
    assert xm655.main(["--channel", "ADC", "224", "1"]) == 1
    assert xm655.main(["--freq", "1000", "--budget"]) == 0
    out = capsys.readouterr().out
    assert "at the ADC (dBFS)                   -4.74" in out
    assert "in a complex capture (dBFS)        -10.76" in out       # half the amplitude, 6.02 dB less
