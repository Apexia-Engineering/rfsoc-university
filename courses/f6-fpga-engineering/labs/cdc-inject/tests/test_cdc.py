# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F6 module 9: the same crossings with a perfect flip-flop and with one that misbehaves."""
from __future__ import annotations

from pathlib import Path

import pytest

import f6lab

LAB = Path(__file__).resolve().parent.parent
COMMON = ["meta_ff", "sync_bits"]


def go(monkeypatch, top: str, test: str, window: int, **env: object) -> None:
    for k, v in {"WINDOW_PS": window, "LABEL": top, **env}.items():
        monkeypatch.setenv(k, str(v))
    f6lab.run(LAB, [*COMMON, top], top, "cocotb_cdc", {"WINDOW_PS": window}, tag=f"{top}_{window}", testcase=test)


def test_ordinary_simulation_sees_nothing(monkeypatch):
    """The broken crossing, simulated the usual way: not one wrong value."""
    go(monkeypatch, "bus_binary", "bus", 0)


@pytest.mark.parametrize("window", [15, 100])
def test_binary_bus_breaks_when_capture_is_random(monkeypatch, window):
    """Now it must fail, at the rate the arithmetic in module 9 gives: (2W/T)/3."""
    rate = 2 * window / 10_000 / 3
    go(monkeypatch, "bus_binary", "bus", window, BAD_MIN=0.6 * rate, BAD_MAX=1.4 * rate, SAMPLES=30_000 if window < 50 else 8_000)


@pytest.mark.parametrize("window", [0, 100])
def test_your_gray_bus(monkeypatch, window):
    go(monkeypatch, "bus_gray", "bus", window)


@pytest.mark.parametrize("window", [0, 100])
def test_your_pulse_crossing(monkeypatch, window):
    go(monkeypatch, "pulse_cross", "pulses", window)


@pytest.mark.parametrize(("window", "towards"), [(0, "fast"), (100, "fast"), (100, "slow")])
def test_request_and_acknowledge(monkeypatch, window, towards):
    """Towards the slow clock the sender must really wait for the acknowledge, or words are overwritten."""
    go(monkeypatch, "word_cross", "words", window, TOWARDS=towards)
