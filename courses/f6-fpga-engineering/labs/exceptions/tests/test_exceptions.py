# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F6 module 13: what each constraint file hides, and what the circuit does regardless."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB))
import compare  # noqa: E402
import sta  # noqa: E402


@pytest.fixture(scope="module")
def table():
    nets = {n: compare.netlist(n) for n in (8, 16)}
    return {(n, f.stem): compare.row(sta.load(js, f)) for n, js in nets.items() for f in compare.FILES}


def test_clocks_only_fails(table):
    r = table[8, "0-clocks-only"]
    assert r["wns"] < 0 and r["ignored"] == 0


def test_right_constraints_pass_then_catch_the_growth(table):
    assert table[8, "1-right"]["failing"] == 0 and table[8, "1-right"]["ignored"] == 0
    assert table[16, "1-right"]["failing"] > 0


def test_false_path_passes_both_times(table):
    """The same WNS as the right file, and it never notices that the design stopped working."""
    assert table[8, "2-false-path"]["wns"] == pytest.approx(table[8, "1-right"]["wns"])
    r = table[16, "2-false-path"]
    assert r["failing"] == 0 and r["peak"] == "not checked" and r["ignored"] > 0


def test_clock_groups_switch_the_limits_off(table):
    assert table[8, "3-overridden"]["ignored"] == 13       # 12 bits of limit and go


def test_typo_relaxes_a_register_too_many(table):
    assert table[8, "1-right"]["relaxed"] == "peak"
    assert table[8, "4-typo"]["relaxed"] == "peak, phase"
    assert table[8, "4-typo"]["wns"] == pytest.approx(table[8, "1-right"]["wns"])


def test_the_circuit_does_not_read_constraints():
    assert compare.wrong_loads(7.93, 4) == 0
    assert compare.wrong_loads(7.93, 3) == 0
    assert compare.wrong_loads(7.93, 2) > 90
    assert compare.wrong_loads(7.93, 1) > 90
