# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
import sys
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(LAB), str(LAB.parent)]
import c210lab  # noqa: E402
import nco_words as w  # noqa: E402


@pytest.mark.parametrize("hdl", c210lab.hdls())
def test_nco_bank(hdl):
    c210lab.run(__file__, hdl, ["nco_ch", "nco_bank"], "nco_bank", "tb_nco_bank",
                parameters={"N_CH": 4, "ACC_W": 48, "PH_W": 18})


def test_phase_words_match_the_tables_in_pg269():
    assert w.phase_word(90) == 0x1_0000
    assert w.phase_word(-90) & 0x3FFFF == 0x3_0000
    assert w.phase_word(-180) & 0x3FFFF == 0x2_0000
    assert abs(w.phase_of(w.phase_word(41.0)) - 41.0) < w.PHASE_STEP


def test_frequency_and_gain_words():
    assert w.freq_word(4915.2 / 4, 4915.2) == 0x4000_0000_0000
    assert w.gain_word(1.0) == 8192


def test_one_sysref_period_late():
    assert w.slip_deg(2000.0, 1 / 7.68) == pytest.approx(150.0)
    assert w.slip_deg(2000.0, 2 / 7.68) == pytest.approx(-60.0)
    assert w.slip_deg(1996.8, 1 / 7.68) == pytest.approx(0.0, abs=1e-6)     # a whole number of cycles
