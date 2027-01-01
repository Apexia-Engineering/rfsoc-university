# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F8 module 7: is your speed-up arithmetic right, and is every timed version bit-true?"""
from __future__ import annotations

import sys
from math import inf, isclose
from pathlib import Path

import pytest

import f8lab

LAB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB))
import bench  # noqa: E402

mine = f8lab.load(LAB / f8lab.which() / "speedup.py", f"speedup_{f8lab.which()}")


def near(got: float, want: float, what: str) -> None:
    assert isclose(got, want, rel_tol=1e-9), f"{what}: got {got:.6g}, expected {want:.6g}"


def test_rate():
    near(mine.fpga_rate(300e6, 4), 1.2e9, "4 samples per clock at 300 MHz")
    near(mine.fpga_rate(300e6, 1 / 31), 300e6 / 31, "one sample every 31 clocks")


def test_block_time_counts_the_latency():
    near(mine.fpga_block_time(1, 300e6, 1, 8), 8 / 300e6, "one sample through 8 clocks of latency")
    near(mine.fpga_block_time(4096, 300e6, 4, 8), (8 + 1023) / 300e6, "4096 samples, 4 per clock")
    near(mine.fpga_block_time(4097, 300e6, 4, 8), (8 + 1024) / 300e6, "4097 samples need one more clock than 4096")


def test_offload_counts_the_trip():
    near(mine.offload_time(65536, 50e-6, 1e9, 30e-6), 30e-6 + 65536 * 2 / 1e9, "a slow link sets the pace")
    near(mine.offload_time(65536, 500e-6, 1e9, 30e-6), 530e-6, "a slow filter sets the pace")


def test_break_even():
    near(mine.break_even(100e6, 300e6, 20e-6), 3000, "100 MSPS processor, 300 MSPS link, 20 us to set up")
    assert mine.break_even(400e6, 300e6, 20e-6) == inf, "a processor faster than the link never breaks even"


@pytest.mark.parametrize("name", [n for n in bench.versions() if "32-bit" not in n])
def test_versions_are_bit_true(name):
    assert bench.is_bit_true(bench.versions()[name]), f"{name} does not match the golden vectors"


@pytest.mark.parametrize("name", [n for n in bench.versions() if "32-bit" in n])
def test_the_32_bit_sum_is_caught(name):
    assert not bench.is_bit_true(bench.versions()[name]), "a 32-bit sum should fail on the loud parts of the vectors"


def test_no_part_of_the_split_sum_can_wrap():
    for a, b in ((0, 14), (14, 16), (16, 21), (21, 31)):      # the cuts in fir_parts
        worst = sum(abs(int(h)) for h in bench.H[a:b]) * 2**15
        assert worst < 2**31, f"taps {a} to {b - 1} can add up to {worst}, which does not fit 32 bits"


def test_the_timer_runs():
    assert bench.best_time(bench.numpy_float64, bench.block(256), budget=0.01) > 0
