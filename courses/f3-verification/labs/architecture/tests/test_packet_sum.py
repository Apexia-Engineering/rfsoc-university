# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F3 module 1: a layered testbench for packet_sum. Yours to finish.

    Driver      turns a list of packets into wiggling pins            (given, and right)
    Sink        plays the block that takes the totals                 (given, and right)
    Monitor     watches one interface and reports what really moved   (given, and right)
    predict     the model: what the totals must be                    (wrong: step 1)
    Scoreboard  compares the two                                      (too trusting: step 2)
    tests       what to send                                          (too kind: step 3)

It passes. That is the problem: `make grade` shows how little that means.
"""
import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, RisingEdge


class Driver:
    """Sends packets. `gap` is the chance, each clock, of having nothing to send."""

    def __init__(self, dut, gap=0.0, seed=1):
        self.dut, self.gap, self.rng = dut, gap, random.Random(seed)
        dut.s_valid.value = 0
        dut.s_last.value = 0
        dut.s_data.value = 0

    async def send(self, packets):
        d = self.dut
        for packet in packets:
            for i, sample in enumerate(packet):
                while self.rng.random() < self.gap:
                    await RisingEdge(d.clk)
                d.s_data.value = sample
                d.s_last.value = i == len(packet) - 1
                d.s_valid.value = 1
                await RisingEdge(d.clk)
                while d.s_ready.value != 1:       # not taken yet: keep offering it
                    await RisingEdge(d.clk)
                d.s_valid.value = 0


async def sink(dut, stall=0.0, seed=2):
    """Takes totals. `stall` is the chance, each clock, of not being ready."""
    rng = random.Random(seed)
    while True:
        dut.m_ready.value = rng.random() >= stall
        await RisingEdge(dut.clk)


async def monitor(clk, valid, ready, read, seen):
    """Append read() to `seen` on every clock edge where a transfer happens."""
    while True:
        await RisingEdge(clk)
        if valid.value == 1 and ready.value == 1:
            seen.append(read())


# Step 1. At the last sample of a packet, this reads the design's own accumulator and adds that
# sample. Whose arithmetic is being checked? Replace it: take the (sample, last) pairs that went
# in, do the adding here, and never look inside the design.
def predict(samples):
    """The model: one total per packet, from what the input monitor saw."""
    return [acc + sample for sample, last, acc in samples if last]


# Step 2. zip() stops at the shorter list. What does this say if only one total ever comes out?
# And if none do?
def score(went_in, came_out):
    """The scoreboard. Returns the number of checks."""
    expected = predict(went_in)
    for i, (got, want) in enumerate(zip(came_out, expected)):
        assert got == want, f"packet {i}: total {got}, expected {want} (difference {got - want})"
    return len(expected)


async def run(dut, packets, gap=0.0, stall=0.0):
    """Build the bench around the design, send the packets, wait for the last total, and score."""
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    driver = Driver(dut, gap)
    dut.m_ready.value = 0
    dut.rst.value = 1
    await ClockCycles(dut.clk, 2)
    dut.rst.value = 0

    went_in, came_out = [], []
    cocotb.start_soon(monitor(dut.clk, dut.s_valid, dut.s_ready,
                              lambda: (dut.s_data.value.to_signed(), dut.s_last.value == 1, dut.acc.value.to_signed()), went_in))
    cocotb.start_soon(monitor(dut.clk, dut.m_valid, dut.m_ready,
                              lambda: dut.m_sum.value.to_signed(), came_out))
    cocotb.start_soon(sink(dut, stall))

    await driver.send(packets)
    await ClockCycles(dut.clk, 50)                # long enough for any stalled total to leave
    dut._log.info("%d totals checked", score(went_in, came_out))


# Step 3. Add tests until `make grade` catches everything. Read the specification at the top of
# rtl/packet_sum.sv line by line, and ask of each line: which of my tests would notice if this
# were not true? run() already takes `gap` and `stall`.
@cocotb.test()
async def simple(dut):
    """Three short packets with no gaps and no stalls."""
    await run(dut, [[1, 2, 3], [10, 20], [5, 6, 7, 8]])
