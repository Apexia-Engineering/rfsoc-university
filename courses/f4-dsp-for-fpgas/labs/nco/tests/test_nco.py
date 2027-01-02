# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F4 module 5: nco against nco.py, and the spur levels the lesson quotes."""
from __future__ import annotations

import sys
from pathlib import Path

import cocotb
import numpy as np
import pytest
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge

import f4lab

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import nco as model  # noqa: E402

LATENCY = 3  # clocks from a phase in the accumulator to its sine at the output


async def run(dut, ftw: int, n: int) -> tuple[np.ndarray, np.ndarray]:
    """n samples of (cos, sin), starting at phase 0."""
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    dut.ftw.value = ftw
    dut.rst.value = 1
    for _ in range(LATENCY + 2):  # the whole pipeline holds phase 0 by now
        await FallingEdge(dut.clk)
    dut.rst.value = 0
    c, s = [], []
    for _ in range(LATENCY):
        await FallingEdge(dut.clk)
    for _ in range(n):
        c.append(dut.cos.value.to_signed())
        s.append(dut.sin.value.to_signed())
        await FallingEdge(dut.clk)
    return np.array(c), np.array(s)


def compare(got, want, what: str) -> None:
    bad = np.nonzero(got != want)[0]
    assert len(bad) == 0, f"{what}: sample {bad[0]} is {got[bad[0]]}, the model says {want[bad[0]]}"


@cocotb.test()
async def one_full_turn(dut):
    """Step through all 1024 table phases once. Each quarter of the output tests one quadrant."""
    c, s = await run(dut, 1 << 22, 1024)
    want_c, want_s = model.nco(1024, 1 << 22)
    for q in range(4):
        part = slice(256 * q, 256 * (q + 1))
        compare(s[part], want_s[part], f"sin, quadrant {q}")
        compare(c[part], want_c[part], f"cos, quadrant {q}")


@cocotb.test()
async def odd_tuning_words(dut):
    """Tuning words that use every accumulator bit, one of them a negative frequency."""
    for ftw in (0x0A6AAAAB, 0xF1234567, 1):
        c, s = await run(dut, ftw, 600)
        want_c, want_s = model.nco(600, ftw)
        compare(c, want_c, f"cos at tuning word 0x{ftw:08X}")
        compare(s, want_s, f"sin at tuning word 0x{ftw:08X}")


def test_spurs_follow_the_phase_bits() -> None:
    for p, rule, typical, worst in model.spur_rows():
        assert typical == pytest.approx(rule, abs=0.5)
        assert worst == pytest.approx(rule + 3.92, abs=0.1)
    assert model.worst_spur(6553 << 16, 10, dither=True) < -85


def test_spurs_over_a_channel_raster() -> None:
    """An error that repeats every q samples makes a line (pi/q) / sin(pi/q) larger than 2**-P. One channel in six has q = 2."""
    got = [spur for _, _, spur in model.raster_rows()]
    for spur, q in zip(got, (3, 2, 3, 6, 1, 6, 3, 2)):
        want = -20 * np.log10(2) * 12 + 20 * np.log10((np.pi / q) / np.sin(np.pi / q)) if q > 1 else None
        assert spur == pytest.approx(want, abs=0.1) if want else spur < -110


def test_no_spurs_when_no_phase_bits_are_cut() -> None:
    assert model.worst_spur(103 << 22, 10) < -105


def test_the_table_mirrors_exactly() -> None:
    c, s = model.nco(1024, 1 << 22)
    assert np.array_equal(s, -s[::-1]), "a sine sampled half a step off the axis is odd about the middle"
    assert s.sum() == 0 and c.sum() == 0


@pytest.mark.parametrize("hdl", f4lab.hdls())
def test_nco(hdl) -> None:
    f4lab.run(__file__, hdl, ["quarter_sine", "nco"], "nco", "test_nco")
