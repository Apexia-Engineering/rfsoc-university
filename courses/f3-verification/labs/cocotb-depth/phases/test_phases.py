# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""What does a signal read as, just after each trigger? Run it with `make phases`."""
import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, ReadOnly, RisingEdge, Timer


@cocotb.test()
async def what_you_read(dut):
    rows = []

    def look(when):
        rows.append((when, *(int(s.value) for s in (dut.d, dut.q, dut.d_plus_1))))

    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    dut.d.value = 5
    for _ in range(3):
        await RisingEdge(dut.clk)
    look("edge A, before writing anything")
    dut.d.value = 7
    look("the line after d.value = 7")
    await ReadOnly()
    look("ReadOnly, same instant")
    await FallingEdge(dut.clk)
    look("FallingEdge, 5 ns later")
    await RisingEdge(dut.clk)
    look("edge B")
    await ReadOnly()
    look("ReadOnly, same instant")
    await Timer(1, "ns")
    look("1 ns after edge B")

    for when, *values in [("just after", "d", "q", "d+1"), *rows]:
        print("PHASE " + f"{when:<34}" + "".join(f"{v:>5}" for v in values))
    assert rows[4][2] == 5 and rows[5][2] == 7, "the edge-B rows should read 5, then 7"
