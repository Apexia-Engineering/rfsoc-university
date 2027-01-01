# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The MTBF arithmetic against Xilinx's published measurement and against itself."""
from __future__ import annotations

import math
import random
import subprocess
import sys
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB))
import mtbf  # noqa: E402


def test_tau_from_xapp094():
    """XAPP094 table 1: the MTBF fell from 60 s to 1.69 ms when the settling time shrank by 385 ps."""
    tau_ps = 385 / math.log(60.0 / 1.69e-3)
    assert tau_ps == pytest.approx(mtbf.TAU_NS * 1000, rel=0.01)


def test_hand_calculation():
    """Two flip-flops at 307.2 MHz with 2.22 ns of wire between them: about three days."""
    t = mtbf.settling_ns(307.2, 2, 2.22)
    assert t == pytest.approx(1000 / 307.2 - 0.08 - 2.22 - 0.03)
    days = math.exp(t / 0.0368) / (0.1e-9 * 307.2e6 * 10e6) / 86400
    assert 2.9 < days < 3.3
    assert 10 ** mtbf.log10_mtbf_s(t, 307.2, 10) / 86400 == pytest.approx(days, rel=1e-6)


def test_target_round_trip():
    for years in (1, 1e3, 1e9):
        t = mtbf.settling_for(years * mtbf.YEAR, 307.2, 10)
        assert 10 ** mtbf.log10_mtbf_s(t, 307.2, 10) / mtbf.YEAR == pytest.approx(years, rel=1e-6)


def test_what_moves_it():
    base = mtbf.log10_mtbf_s(1.0, 300, 10)
    assert mtbf.log10_mtbf_s(1.0, 300, 20) == pytest.approx(base - math.log10(2))            # twice the data, half the MTBF
    assert mtbf.log10_mtbf_s(1.0, 300, 10, count=1000) == pytest.approx(base - 3)            # a thousand of them, a thousandth
    assert mtbf.log10_mtbf_s(1.0 + mtbf.TAU_NS * math.log(10), 300, 10) == pytest.approx(base + 1)  # 85 ps more, ten times longer
    assert mtbf.settling_ns(307.2, 3) == pytest.approx(2 * mtbf.settling_ns(307.2, 2))


def test_monte_carlo():
    """Draw random arrival times and count late ones: the formula must come out."""
    rng = random.Random(1)
    tau, tw, t_clk, f_data, settle = 0.05, 0.2, 2.0, 100.0, 0.15      # ns, ns, ns, MHz, ns: fast to fail on purpose
    n, late = 400_000, 0
    for _ in range(n):                                                # one data change each
        gap = rng.random() * t_clk                                    # where in the clock period it lands
        if gap < tw:                                                  # inside the window: how long to settle?
            late += -tau * math.log(rng.random()) > settle
    seconds = n / (f_data * 1e6)
    assert seconds / late == pytest.approx(10 ** mtbf.log10_mtbf_s(settle, 1000 / t_clk, f_data, tau, tw), rel=0.05)


def test_command_line():
    out = subprocess.run([sys.executable, str(LAB / "mtbf.py"), "--fclk", "307.2", "--fdata", "10", "--route", "2.22", "--target", "1e9"],
                         capture_output=True, text=True, check=True).stdout
    assert "3.1" in out and "days" in out and "short" in out
