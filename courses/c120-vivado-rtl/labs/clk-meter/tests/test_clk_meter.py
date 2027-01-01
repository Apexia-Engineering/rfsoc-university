# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

import c120lab

LAB = Path(__file__).resolve().parent.parent
VIVADO = LAB.parent / "clk-meter-vivado"
sys.path[:0] = [str(LAB.parent / "tcl"), str(LAB), str(VIVADO / "sw")]
import clk_meter  # noqa: E402
import dryrun  # noqa: E402
import plclk  # noqa: E402

needs_tcl = pytest.mark.skipif(not dryrun.AVAILABLE, reason="needs Tcl (Ubuntu package tcl)")
EXPECT = json.loads((LAB / "expect.json").read_text())


# ------------------------------------------------------------------ the logic: your part
def test_clk_meter():
    c120lab.run(LAB, ["clk_meter"], "clk_meter", "cocotb_clk_meter", {"GATE": 200})


def test_the_expected_register_count():
    got = c120lab.cells([c120lab.source(LAB, "clk_meter")], "clk_meter", LAB / "build" / c120lab.hdl() / "cells")
    assert got["registers"] == EXPECT["core_registers"]


# ------------------------------------------------------------------ the arithmetic
@pytest.mark.parametrize(("want", "got"), [
    (100, 99.99999), (300, 299.99997), (2, 1.9999998), (307.2, 299.99997), (245.76, 249.999975)])
def test_reachable_clocks(want, got):
    assert plclk.nearest(want)[0] == pytest.approx(got, rel=1e-7)


def test_published_designs_agree():
    """Vivado's own 'actual' values in PYNQ's 4x2 base design: 99.999985 and 299.999939 MHz.
    Vivado rounds on the way, so we agree to a tenth of a part per million."""
    assert plclk.nearest(100)[0] == pytest.approx(99.999985, rel=1e-7)
    assert plclk.nearest(300)[0] == pytest.approx(299.999939, rel=2e-7)


def test_decode():
    # Real Digital's psu_init.c writes 0x01010F00. After power-on the register holds 0x00052000 (UG1085).
    assert "IOPLL / 15 / 1, 99.99999" in plclk.decode(0x01010F00) and plclk.decode(0x01010F00).endswith("clock on")
    assert plclk.decode(0x00052000).endswith("clock OFF")


# ------------------------------------------------------------------ scripts and software
@needs_tcl
def test_build_script(tmp_path):
    clocks = "clk_pl_0 10.000 clk_pl_1 3.333 sys_clk 10.000"
    r = dryrun.run(VIVADO / "build.tcl", tmp_path, HDL=c120lab.hdl(), MOCK_MINE=EXPECT["core_registers"], MOCK_CLOCKS=clocks)
    assert r.code == 0, r.out
    assert r.ports == {"clk": ("O", 1), "meas_clk": ("O", 1), "status": ("I", 32)}
    assert r.addresses == {"gpio": (clk_meter.BASE, 0x10000)}
    gate = c120lab.python(LAB.parent / "first-build" / "solution", "gate.py")
    assert not gate.judge(r.numbers, EXPECT)


def test_constraints():
    """S2's pins and bias for the 100 MHz clock, and every pair of clocks declared unrelated."""
    xdc = (VIVADO / "clk_meter.xdc").read_text()
    for need in ("PACKAGE_PIN AM15", "PACKAGE_PIN AN15", "DQS_BIAS TRUE", "EQUALIZATION EQ_LEVEL0", "-period 10.000"):
        assert need in re.sub(r" +", " ", xdc), need
    assert xdc.count("-group") == 3


class FakeGpio:
    def __init__(self, readings):
        self.readings = iter(readings)

    def read(self, offset):
        assert offset == 0x8
        return next(self.readings)


def test_python_driver():
    def word(updates, edges):
        return updates << 24 | edges

    sleep = lambda s: None  # noqa: E731
    assert clk_meter.measure_mhz(FakeGpio([word(7, 2_999_999), word(9, 3_000_000)]), sleep) == 300.0
    with pytest.raises(RuntimeError, match="stands still"):
        clk_meter.measure_mhz(FakeGpio([word(7, 3_000_000), word(7, 3_000_000)]), sleep)
