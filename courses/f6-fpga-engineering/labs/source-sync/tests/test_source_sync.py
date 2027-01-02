# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F6 module 12: the I/O budget against AMD's formulas, and a DDR receiver against a modelled link."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

import f6lab

LAB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB))
import io_budget as io  # noqa: E402

SOURCES = ["../cdc-inject/rtl/meta_ff", "iddr_model", "bit_align", "ddr_rx"]


def test_eye(monkeypatch):
    monkeypatch.setenv("WINDOW_PS", "170")
    f6lab.run(LAB, SOURCES, "ddr_rx", "cocotb_ddr", {"WINDOW_PS": 170}, tag="eye", testcase="eye")


def test_words_after_training(monkeypatch):
    monkeypatch.setenv("WINDOW_PS", "0")
    f6lab.run(LAB, SOURCES, "ddr_rx", "cocotb_ddr", {"WINDOW_PS": 0}, tag="words", testcase="words_after_training")


def test_system_synchronous_input():
    d = io.system_in(10.0, (1.5, 5.0), (0.5, 0.6), (0.4, 0.5), (0.4, 0.5))
    assert (d.hi, d.lo) == (pytest.approx(5.7), pytest.approx(1.9))
    assert d.left_inside == pytest.approx(4.3)
    assert not io.warnings(d, False)


def test_system_synchronous_output():
    d = io.system_out(10.0, 2.0, 0.5, (0.5, 0.6), (0.4, 0.5), (0.4, 0.5))
    assert (d.hi, d.lo) == (pytest.approx(2.7), pytest.approx(-0.1))


def test_ddr_center_and_edge():
    c = io.ddr_in_center(4.0, 0.6, 0.6)
    assert (c.hi, c.lo, c.valid_window) == (pytest.approx(1.4), pytest.approx(0.6), pytest.approx(1.2))
    e = io.ddr_in_edge(4.0, 0.25)
    assert (e.hi, e.lo, e.valid_window) == (0.25, -0.25, pytest.approx(1.5))
    text = io.xdc(c, "rx_clk", "rx_d", True)
    assert text.count("-clock_fall -add_delay") == 2 and text.count("\n") == 3


def test_backwards_sign_is_caught():
    d = io.Delays("input", -5.7, -1.9, 10.0, [])
    assert len(io.warnings(d, False)) == 2
    assert d.left_inside == pytest.approx(15.7)      # more than the clock period: impossible
