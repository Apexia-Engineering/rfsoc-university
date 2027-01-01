# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

import c120lab

LAB = Path(__file__).resolve().parent.parent
VIVADO = LAB.parent / "first-build-vivado"
sys.path.insert(0, str(LAB.parent / "tcl"))
import dryrun  # noqa: E402

EXPECT = json.loads((LAB / "expect.json").read_text())
GOOD = json.loads((LAB / "builds" / "good-1-plain.json").read_text())
gate = c120lab.python(LAB, "gate.py")


# ------------------------------------------------------------------ the gate: your part
@pytest.mark.parametrize("path", sorted((LAB / "builds").glob("*.json")), ids=lambda p: p.stem)
def test_gate(path):
    reasons = gate.judge(json.loads(path.read_text()), EXPECT)
    if path.stem.startswith("good"):
        assert not reasons, f"{path.stem} is fine, but the gate said {reasons}"
    else:
        assert reasons, f"{path.stem} must not reach a board, and the gate let it through"


def test_gate_works_for_another_design():
    """Nothing in the gate may be fixed to this design's numbers."""
    expect = {"part": "xczu7ev-ffvc1156-2-e", "clocks": {"fast": 2.0, "slow": 8.0}, "core_registers": 900}
    n = {**GOOD, "part": expect["part"], "clocks": dict(expect["clocks"]), "core_registers": 900, "wns": 2.5}
    assert not gate.judge(n, expect), "2.5 ns of slack is possible: the slow clock has a period of 8 ns"
    assert gate.judge({**n, "clocks": {"slow": 8.0}}, expect), "the fast clock is missing"


# ------------------------------------------------------------------ the design
def test_heartbeat():
    c120lab.run(LAB, ["first_build"], "first_build", "cocotb_first_build", {"BITS": 6})


def test_the_expected_register_count():
    """expect.json holds what a person worked out. Here a synthesizer agrees."""
    got = c120lab.cells([c120lab.source(LAB, "first_build")], "first_build", LAB / "build" / c120lab.hdl() / "cells")
    assert got["registers"] == EXPECT["core_registers"] == 27


# ------------------------------------------------------------------ the scripts and the pins
@pytest.mark.skipif(not dryrun.AVAILABLE, reason="needs Tcl (Ubuntu package tcl)")
def test_build_script(tmp_path):
    r = dryrun.run(VIVADO / "build.tcl", tmp_path, HDL=c120lab.hdl(), MOCK_MINE=27)
    assert r.code == 0, r.out
    assert r.ports == {"clk": ("O", 1), "resetn": ("O", 1)}
    assert set(r.numbers) == set(GOOD), "the script and builds/ use different names"
    for f in ("first_build_top.bit", "first_build_top.hwh"):
        assert (tmp_path / f).exists()


@pytest.mark.skipif(not dryrun.AVAILABLE, reason="needs Tcl (Ubuntu package tcl)")
@pytest.mark.parametrize(("env", "says"), [
    ({"MOCK_PARTS": ""}, "does not know"), ({"MOCK_BOARDS": ""}, "no board file"),
    ({"MOCK_PRESET": "0"}, "preset did not apply"), ({"MOCK_STOPS": "synth_1"}, "synth_1 stopped"),
    ({"MOCK_STOPS": "impl_1"}, "impl_1 stopped"),
])
def test_build_script_stops(tmp_path, env, says):
    r = dryrun.run(VIVADO / "build.tcl", tmp_path, **env)
    assert r.code == 1 and says in r.out, r.out
    assert not (tmp_path / "first_build_top.bit").exists()


def test_pins():
    """Real Digital's 4x2_LED_PB__SW.xdc and the reference manual, appendix A."""
    pins = c120lab.xdc_pins((VIVADO / "first_build.xdc").read_text())
    assert pins == {f"led[{i}]": (p, "LVCMOS18") for i, p in enumerate(("AR11", "AW10", "AT11", "AU10"))}
