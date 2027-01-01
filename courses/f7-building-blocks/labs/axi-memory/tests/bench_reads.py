# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Not a test: measures read bandwidth against reads in flight. sweep.py runs it."""
from __future__ import annotations

import json
import os

import cocotb

from test_axi_mem import start


@cocotb.test()
async def measure(dut):
    m = await start(dut)
    m.limit = 20_000
    rows = []
    for beats in (4, 16, 64):
        for k in range(1, 9):
            n = 41
            out = await m.read_many([8 * beats * i for i in range(n)], beats, in_flight=k)
            # Count whole rounds of k bursts after the first burst, so the start-up cost is left out.
            last = (n - 1) // k * k
            rows.append({"beats": beats, "in_flight": k, "share": last * beats / (out[last][2] - out[0][2])})
    with open(os.environ["BENCH_OUT"], "w", encoding="utf-8") as f:
        json.dump(rows, f)
