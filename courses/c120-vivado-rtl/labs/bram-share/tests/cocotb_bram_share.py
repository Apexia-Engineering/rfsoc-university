# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""bram_share with a model of the AXI BRAM controller on the processor's side (PG078: byte
addresses, one write enable per byte, data expected one clock after the address)."""
import random
import sys
from pathlib import Path

import cocotb
import numpy as np
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, FallingEdge

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import memtest  # noqa: E402
import spectrum  # noqa: E402

OUT = 0x1000


class Controller:
    """Drives bram_* as AMD's controller does. Inputs change on the falling edge, so no race."""

    def __init__(self, dut):
        self.dut = dut

    async def write(self, offset, value, strobe=0xF):
        d = self.dut
        d.bram_en.value, d.bram_we.value, d.bram_addr.value, d.bram_wdata.value = 1, strobe, offset, value
        await FallingEdge(d.clk)
        d.bram_en.value, d.bram_we.value = 0, 0

    async def read(self, offset):
        d = self.dut
        d.bram_en.value, d.bram_we.value, d.bram_addr.value = 1, 0, offset
        await FallingEdge(d.clk)
        d.bram_en.value = 0
        return int(d.bram_rdata.value)


async def start(dut):
    dut.resetn.value, dut.ctrl.value = 0, 0
    dut.bram_en.value, dut.bram_we.value, dut.bram_addr.value, dut.bram_wdata.value = 0, 0, 0, 0
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    await ClockCycles(dut.clk, 3)
    await FallingEdge(dut.clk)
    dut.resetn.value = 1
    return Controller(dut)


async def run_worker(dut):
    dut.ctrl.value = 1
    await FallingEdge(dut.clk)
    await FallingEdge(dut.clk)
    assert int(dut.status.value) & 3 == 1, "busy should be set after a start"
    for _ in range(3000):
        if int(dut.status.value) & 2:
            break
        await FallingEdge(dut.clk)
    else:
        raise AssertionError("done never came")
    dut.ctrl.value = 0
    await FallingEdge(dut.clk)
    return int(dut.status.value) >> 16


@cocotb.test()
async def the_processor_side(dut):
    """Write every word, read every word, and write single bytes."""
    bus = await start(dut)
    for k in range(1024):
        await bus.write(4 * k, 4 * k)
    got = [await bus.read(4 * k) for k in range(1024)]
    assert memtest.diagnose(got) == "ok"
    await bus.write(0x10, 0xAABBCCDD, strobe=0b0100)
    assert await bus.read(0x10) == 0x00BB0010, "a byte write must leave the other three bytes alone"
    await bus.write(OUT + 8, 0xDEADBEEF)
    assert await bus.read(OUT + 8) == 0, "the processor must not be able to write OUT"


@cocotb.test()
async def every_sample_lands_in_its_place(dut):
    bus = await start(dut)
    rng = random.Random(120)
    for attempt in range(2):
        words = [rng.getrandbits(32) for _ in range(1024)]
        words[5], words[6] = 0x80000001, 0x7FFF8000  # the values that overflow if you are careless
        for k, w in enumerate(words):
            await bus.write(4 * k, w)
        cycles = await run_worker(dut)
        got = [await bus.read(OUT + 4 * k) for k in range(1024)]
        want = [int(v) for v in spectrum.worker(np.array(words, dtype="<u4"))]
        if got != want:
            k = next(i for i in range(1024) if got[i] != want[i])
            lag = next((d for d in range(-4, 5) if all(got[i] == want[i - d] for i in range(100, 200))), None)
            raise AssertionError(f"OUT[{k}] is {got[k]:08X}, expected {want[k]:08X}. "
                                 + (f"Every result sits {lag} words too late." if lag else ""))
        assert cycles == 1027, f"run {attempt}: {cycles} clocks for 1,024 words"


@cocotb.test()
async def reading_one_clock_early_gives_the_word_before(dut):
    """The fault `LateOutput` in faults.py, for real: the logic's side of the RAM takes two clocks.
    Look after one, as a controller set to latency 1 would, and each read shows the one before it."""
    bus = await start(dut)
    for k in range(16):
        await bus.write(4 * k, 4 * k)
    ram = dut.ram
    dut.ctrl.value = 1
    await FallingEdge(dut.clk)
    early = []
    for _ in range(8):  # rd_addr counts 0, 1, 2 ... now
        await FallingEdge(dut.clk)
        early.append((int(ram.rd_addr.value), int(ram.rd_data.value)))
    # Right after an edge rd_addr shows address a. Data for a - 1 was due if one clock were enough.
    assert all(data == 4 * (a - 2) for a, data in early if a >= 2), early
