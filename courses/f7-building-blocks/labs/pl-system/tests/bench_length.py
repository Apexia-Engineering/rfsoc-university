# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Not a test: counts the beats lost in captures of different lengths. length.py runs it."""
from __future__ import annotations

import json
import os

import cocotb

from test_pl_system import driver, start


@cocotb.test()
async def measure(dut):
    s = await start(dut)
    s.busy = float(os.environ["BENCH_BUSY"])
    gap = int(os.environ["BENCH_GAP"])
    rows = []
    for beats in (128, 256, 512, 1024, 2048, 4096):
        got = await driver.capture(s.bus, 0, size=8 * beats, beats=beats, gap=gap, polls=20_000)
        rows.append({"beats": beats, "dropped": got.dropped, "first": driver.first_gap(await s.samples(0, 8 * beats))})
    with open(os.environ["BENCH_OUT"], "w", encoding="utf-8") as f:
        json.dump(rows, f)
