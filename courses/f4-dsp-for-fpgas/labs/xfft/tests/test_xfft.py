# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F4 module 6: the configuration word against PG109's own examples, then the testbench on a stand-in core."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

LAB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB))
import vectors  # noqa: E402
import xfft  # noqa: E402


def test_field_order_matches_pg109() -> None:
    # PG109's packing example: run-time length 8 in a 128-point core, prefix of 4, with FWD_INV at bit 16.
    word, width = xfft.config_word(128, None, True, runtime_length=8, cp_len=4)
    assert width == 24
    assert word & 0xFF == 3 and word >> 8 & 0xFF == 64 and word >> 16 & 1 == 1


def test_schedules_match_pg109() -> None:
    assert xfft.safe_schedule(1024) == [2, 2, 2, 2, 3]
    assert xfft.safe_schedule(512) == [1, 2, 2, 2, 3]
    assert xfft.default_schedule(1024) == [2, 2, 2, 2, 2]
    for bad in ([2, 2, 2, 2, 2], [1, 2, 2, 2], [1, 2, 2, 2, 4]):  # 512 points: the last group holds one stage
        with pytest.raises(ValueError):
            xfft.check_schedule(512, bad)


def test_config_word_for_1024_points() -> None:
    # [2 2 2 2 3] is 10 10 10 10 11, with FWD_INV = 1 below it: 101 0101 0111.
    assert xfft.config_word(1024, [2, 2, 2, 2, 3]) == (0b10101010111, 16)
    assert xfft.config_word(1024, [2, 2, 2, 2, 3], forward=False) == (0b10101010110, 16)


def test_gain() -> None:
    assert xfft.gain(1024, xfft.default_schedule(1024)) == 1
    assert xfft.gain(1024, xfft.safe_schedule(1024)) == 0.5


def test_samples_round_trip() -> None:
    x = np.array([1 - 1j, -32768 + 32767j, 0])
    assert xfft.pack_samples(x)[0] == 0xFFFF0001
    assert np.array_equal(xfft.unpack_samples(xfft.pack_samples(x)), x)


def simulate(folder: Path, schedule: list[int]) -> str:
    vectors.make(folder, schedule)
    tb = LAB / "tb"
    subprocess.run(["iverilog", "-g2012", "-o", "tb.vvp", "-s", "tb_xfft", str(tb / "tb_xfft.sv"), str(tb / "xfft_0_standin.sv")],
                   cwd=folder, check=True)
    return subprocess.run(["vvp", "-n", "tb.vvp"], cwd=folder, check=True, capture_output=True, text=True).stdout


def test_testbench_with_the_safe_schedule(tmp_path: Path) -> None:
    log = simulate(tmp_path, xfft.safe_schedule(256))
    assert "1024 beats out" in log and "tlast events 0" in log
    snr, over = vectors.check(tmp_path, xfft.safe_schedule(256))
    assert not any(over) and min(snr) > 45


def test_too_little_scaling_is_flagged(tmp_path: Path) -> None:
    schedule = [0, 1, 1, 1]
    simulate(tmp_path, schedule)
    snr, over = vectors.check(tmp_path, schedule)
    assert over[0], "a 0.9 full-scale tone with a gain of 32 must overflow"
    assert snr[0] < 5
