# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F6 module 10: a noisy input and an I2C bus."""
from __future__ import annotations

from pathlib import Path

import pytest

import f6lab

LAB = Path(__file__).resolve().parent.parent


def test_input_filter():
    f6lab.run(LAB, ["input_filter"], "input_filter", "cocotb_filter", {"SAMPLES": 8})


@pytest.mark.parametrize(("rise", "stretch"), [(1, 0), (8, 0), (3, 200)], ids=["fast-edges", "slow-edges", "stretching-device"])
def test_i2c_master(monkeypatch, rise, stretch):
    monkeypatch.setenv("RISE", str(rise))
    monkeypatch.setenv("STRETCH", str(stretch))
    f6lab.run(LAB, ["i2c_master"], "i2c_master", "cocotb_i2c", {"QUARTER": 10}, tag=f"i2c_{rise}_{stretch}",
              testcase=["write_then_read_back", "nobody_home"])


def test_i2c_scan():
    f6lab.run(LAB, ["i2c_master"], "i2c_master", "cocotb_i2c", {"QUARTER": 6}, tag="scan", testcase="scan_finds_one_device")
