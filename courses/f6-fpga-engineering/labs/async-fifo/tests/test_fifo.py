# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F6 module 9: async_fifo, first in an ordinary simulation, then on hardware-like wires.

WINDOW_PS: capture is random this close to a clock edge (meta_ff).
SKEW_PS:   the pointer's last bit arrives this much after its first (skewed_bus).
"""
from __future__ import annotations

from pathlib import Path

import pytest

import f6lab

LAB = Path(__file__).resolve().parent.parent
SOURCES = ["../cdc-inject/rtl/meta_ff", "../cdc-inject/rtl/skewed_bus", "../cdc-inject/rtl/sync_bits", "async_fifo"]


def go(monkeypatch, case, window=0, skew=0, wper=10000, rper=3254, tag="") -> None:
    monkeypatch.setenv("WPER", str(wper))
    monkeypatch.setenv("RPER", str(rper))
    f6lab.run(LAB, SOURCES, "async_fifo", "cocotb_fifo", {"WINDOW_PS": window, "SKEW_PS": skew}, tag=tag, testcase=case)


def test_ordinary_simulation(monkeypatch):
    """Perfect wires and perfect flip-flops. The starter passes this."""
    go(monkeypatch, ["random_traffic", "fill_and_drain"], tag="ordinary")


def test_slow_writer_fast_reader(monkeypatch):
    """Wires that differ by more than one read clock. Binary pointers lose or invent words here."""
    go(monkeypatch, ["random_traffic", "fill_and_drain"], window=100, skew=6000, tag="slow_to_fast")


def test_fast_writer_slow_reader(monkeypatch):
    go(monkeypatch, ["random_traffic", "fill_and_drain"], window=100, skew=2500, wper=3254, rper=10000, tag="fast_to_slow")


def test_one_bit_at_a_time(monkeypatch):
    go(monkeypatch, ["one_bit_at_a_time"], tag="one_bit")


def test_gray_code_has_a_limit(monkeypatch):
    """Skew beyond one source clock breaks Gray pointers too. This is what set_bus_skew forbids."""
    with pytest.raises(SystemExit):
        go(monkeypatch, ["random_traffic"], window=100, skew=25000, tag="too_much_skew")
