# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F6 module 8: read two failing reports, then fix one in the code and one in the constraints."""
import os
from pathlib import Path

import pytest
import yaml

import f6lab
import sta

LAB = Path(__file__).resolve().parent.parent
SRC = os.environ.get("F6_SRC", "rtl")


def test_diagnosis():
    d = yaml.safe_load((LAB / SRC / "diagnosis.yaml").read_text())
    assert d["peak8"]["cause"] == "too much logic"
    assert d["peak8"]["logic_levels"] >= 20, "count all the cells on the worst path of the starter"
    assert d["status_cross"]["cause"] == "unrelated clocks"
    assert d["status_cross"]["requirement_ns"] == pytest.approx(0.010, abs=0.001)


def test_peak8_still_finds_the_peak():
    f6lab.run(LAB, ["peak8"], "peak8", "cocotb_peak8")


def test_peak8_meets_timing():
    js = f6lab.synth([f6lab.source(LAB, "peak8")], "peak8", f6lab.build_root(LAB, "peak8"))
    t = sta.load(js, LAB / "constraints" / "peak8.xdc")
    assert not t.no_clock and t.wns >= 0, "\n" + t.summary() + "\n\n" + t.path_report(t.paths[0])


def test_status_cross_is_constrained_honestly():
    js = f6lab.synth([LAB / "rtl" / f"status_cross{f6lab.SUFFIX[f6lab.hdl()]}"], "status_cross", f6lab.build_root(LAB, "status_cross"))
    t = sta.load(js, LAB / SRC / "status_cross.xdc")
    assert not t.warnings, t.warnings
    assert t.wns is not None and t.wns >= 0 and t.whs >= 0, "\n" + t.summary()
    assert not t.no_clock, "removing a clock is not a fix"
    assert {round(c.period, 3) for c in t.clocks.values()} == {3.255, 10.0}, "keep both clocks at their real periods"
    inside = {c: sum(p.launch == p.capture == c for p in t.paths) for c in t.clocks}
    assert all(n >= 5 for n in inside.values()), f"paths inside each clock must still be checked: {inside}"
