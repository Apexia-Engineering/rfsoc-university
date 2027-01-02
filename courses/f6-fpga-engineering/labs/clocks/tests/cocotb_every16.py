# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""q must change once every 16 clocks, and hold the sample that was on d at that edge."""
import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge, Timer


@cocotb.test()
async def one_in_sixteen(dut):
    rng = random.Random(5)
    dut.d.value = 0
    cocotb.start_soon(Clock(dut.clk, 4, unit="ns").start())
    last, before, changes = None, 0, []
    for n in range(400):
        await RisingEdge(dut.clk)
        await Timer(1, "ns")
        now = str(dut.q.value)
        if now != last and last is not None:
            assert int(dut.q.value) == before, f"clock {n}: q is {int(dut.q.value)}, but d was {before} at this edge"
            changes.append(n)
        last = now
        before = (before + rng.randint(1, 255)) % 256      # never the same twice in a row
        dut.d.value = before
    gaps = {b - a for a, b in zip(changes, changes[1:])}
    assert len(changes) >= 23 and gaps <= {16}, f"q changed {len(changes)} times, with gaps of {sorted(gaps)} clocks"
