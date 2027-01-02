# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F3 module 1: a layered testbench for packet_sum (reference answer).

    Driver      turns a list of packets into wiggling pins
    Sink        plays the block that takes the totals, and can stall
    Monitor     watches one interface and reports what really moved across it
    predict     the model: what the totals must be, worked out from the samples that went in
    Scoreboard  compares the two, and refuses to pass if it compared nothing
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


def predict(samples):
    """The model: one total per packet, from the (sample, last) pairs that went in."""
    totals, total = [], 0
    for sample, last in samples:
        total += sample
        if last:
            totals.append(total)
            total = 0
    return totals


def score(went_in, came_out):
    """The scoreboard: every total, in order, and none missing. Returns the number of checks."""
    expected = predict(went_in)
    for i, (got, want) in enumerate(zip(came_out, expected)):
        assert got == want, f"packet {i}: total {got}, expected {want} (difference {got - want})"
    assert len(came_out) == len(expected), f"{len(expected)} packets went in, {len(came_out)} totals came out"
    assert expected, "nothing was checked: no complete packet went in"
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
                              lambda: (dut.s_data.value.to_signed(), dut.s_last.value == 1), went_in))
    cocotb.start_soon(monitor(dut.clk, dut.m_valid, dut.m_ready,
                              lambda: dut.m_sum.value.to_signed(), came_out))
    cocotb.start_soon(sink(dut, stall))

    await driver.send(packets)
    await ClockCycles(dut.clk, 50)                # long enough for any stalled total to leave
    sent = [(s, i == len(p) - 1) for p in packets for i, s in enumerate(p)]
    assert went_in == sent, "the input monitor did not see what the driver was told to send"
    dut._log.info("%d totals checked", score(went_in, came_out))


def noise(rng, n):
    return [rng.randint(-32768, 32767) for _ in range(n)]


@cocotb.test()
async def simple(dut):
    """Three short packets with no gaps and no stalls."""
    await run(dut, [[1, 2, 3], [10, 20], [-5, -6, -7, -8]])


@cocotb.test()
async def one_sample_packets(dut):
    """A total every clock: the case with no time to recover."""
    await run(dut, [[k] for k in range(1, 40)])


@cocotb.test()
async def worst_case(dut):
    """The longest packets of the largest samples. Nothing else reaches the top bits of the sum."""
    await run(dut, [[-32768] * 256, [32767] * 256, [1]])


@cocotb.test()
async def gaps_and_stalls(dut):
    """300 random packets with random gaps going in and random stalls coming out."""
    rng = random.Random(3)
    await run(dut, [noise(rng, rng.randint(1, 12)) for _ in range(300)], gap=0.3, stall=0.6)
