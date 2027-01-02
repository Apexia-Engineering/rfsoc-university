# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""220 module 1: the alignment count, against brute force and against TI's worked examples."""
import sys
from fractions import Fraction as F
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import ref_plan as rp  # noqa: E402


@pytest.mark.parametrize("ref, out, n", [
    (40, 40, 1),            # TI SNAA294 section 4.2.1
    (60, 40, 3),            # TI SNAA294 section 4.2.2
    (25, 100, 1),           # section 4.2.3
    (10, "7.68", 125),
    (10, 5, 2),
    (5, 5, 1),
    ("7.68", "7.68", 1),
    ("245.76", "7.68", 32),
])
def test_alignments(ref, out, n):
    assert rp.alignments(ref, out) == n


def test_plans_are_consistent():
    for p in rp.PLANS.values():
        pfd1 = p.ref / p.r1
        assert (p.vcxo / pfd1).denominator == 1 or p.zero_delay
        assert (p.sysref / pfd1).denominator == 1 if p.zero_delay else True
        assert (p.vco / (p.vcxo / p.r2)).denominator == 1
        assert (p.fs / p.sysref).denominator == 1, "SYSREF must divide the sample clock"


@pytest.mark.parametrize("key", ["mts", "fixed"])
def test_positions_match_brute_force(key):
    assert rp.positions(rp.PLANS[key]) == rp.spread(rp.PLANS[key])


def test_pynq_plan_is_as_good_as_random():
    sysref, clock = rp.positions(rp.PLANS["pynq"])
    assert (sysref, clock) == (8000, 200)
    assert rp.spread(rp.PLANS["pynq"], 4000)[1] == clock


def test_fixed_plan_never_moves():
    assert all(ds == 0 and ph == 0 for ds, ph in rp.two_boards(rp.PLANS["fixed"], 200, 1000))


def test_mts_plan_steps():
    seen = {(round(ds), round(ph)) for ds, ph in rp.two_boards(rp.PLANS["mts"], 400, 1000)}
    assert {abs(ds) for ds, _ in seen} == {0, 100}          # one 10 MHz period
    assert {abs(ph) for _, ph in seen} == {0, 45}           # one period of the 8 GHz VCO at 1 GHz
    assert rp.PLANS["mts"].fs / rp.PLANS["mts"].ref == F(400)
