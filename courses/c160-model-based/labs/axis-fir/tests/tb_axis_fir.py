# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""cocotb tests: nothing lost, nothing repeated, TLAST in place, and the AXI4-Stream rules kept.

Signals are driven and read on the falling edge, half a clock from the edge the design uses.
"""
from __future__ import annotations

import random

import cocotb
import numpy as np
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge

H = np.array([78, -30, -390, -817, -273, 2259, 6231, 9325, 9325, 6231, 2259, -273, -817, -390, -30, 78])


def model(x: np.ndarray) -> np.ndarray:
    """The smoke-test filter of S6: exact sum, round half to even at bit 15, saturate."""
    acc = np.convolve(x, H)[:len(x)]
    floor, rest = acc >> 15, acc & 0x7FFF
    return np.clip(floor + ((rest > 0x4000) | ((rest == 0x4000) & (floor & 1 == 1))), -32768, 32767)


async def run(dut, x, send_if, take_if, limit=20000):
    """Send x in packets of 10. send_if() and take_if() decide, clock by clock, whether the
    source has a sample and whether the receiver is ready. Returns [(value, last)], clocks."""
    cocotb.start_soon(Clock(dut.aclk, 4, unit="ns").start())
    dut.aresetn.value = 0
    dut.s_axis_tvalid.value = 0
    dut.s_axis_tlast.value = 0
    dut.s_axis_tdata.value = 0
    dut.m_axis_tready.value = 0
    for _ in range(4):
        await FallingEdge(dut.aclk)
    dut.aresetn.value = 1

    out, n, clocks, held, offered = [], 0, 0, None, False
    while len(out) < len(x):
        clocks += 1
        assert clocks < limit, f"{n} samples went in and only {len(out)} came out"
        if not offered and n < len(x):                # once offered, a sample stays until it is taken
            offered = send_if()
        dut.s_axis_tvalid.value = int(offered)
        dut.s_axis_tdata.value = int(x[n]) & 0xFFFF if offered else 0xBAD
        dut.s_axis_tlast.value = int(offered and n % 10 == 9)
        dut.m_axis_tready.value = int(take_if())
        await cocotb.triggers.Timer(1, unit="ns")     # let the combinational ready settle
        sent = offered and int(dut.s_axis_tready.value)
        valid, ready = int(dut.m_axis_tvalid.value), int(dut.m_axis_tready.value)
        beat = (dut.m_axis_tdata.value.to_signed(), int(dut.m_axis_tlast.value)) if valid else None
        if held is not None:
            assert beat == held, f"after {len(out)} samples: a waiting output changed from {held} to {beat}"
        held = beat if valid and not ready else None
        if valid and ready:
            out.append(beat)
        await FallingEdge(dut.aclk)
        if sent:
            n, offered = n + 1, False
    return out, clocks


def check(x, out):
    want = model(x)
    for k, (value, last) in enumerate(out):
        assert value == want[k], f"sample {k}: expected {want[k]}, got {value}"
        assert last == (k % 10 == 9), f"sample {k}: TLAST is {last}"


def samples(n):
    return np.random.default_rng(2).integers(-32768, 32768, n)


@cocotb.test()
async def full_speed(dut):
    """Nobody waits: one sample per clock, plus a few clocks of latency."""
    x = samples(200)
    out, clocks = await run(dut, x, lambda: True, lambda: True)
    check(x, out)
    assert clocks <= len(x) + 12, f"{clocks} clocks for {len(x)} samples: it does not keep up"


@cocotb.test()
async def receiver_says_wait(dut):
    """A receiver that is ready one clock in three. Samples must wait, not vanish."""
    x, r = samples(200), random.Random(3)
    out, _ = await run(dut, x, lambda: True, lambda: r.random() < 0.33)
    check(x, out)


@cocotb.test()
async def source_has_gaps(dut):
    x, r = samples(200), random.Random(4)
    out, _ = await run(dut, x, lambda: r.random() < 0.4, lambda: True)
    check(x, out)


@cocotb.test()
async def both_at_random(dut):
    x, r = samples(600), random.Random(5)
    out, _ = await run(dut, x, lambda: r.random() < 0.7, lambda: r.random() < 0.7)
    check(x, out)


@cocotb.test()
async def a_long_stall(dut):
    """The receiver stops for 50 clocks in the middle of a packet."""
    x, clock = samples(120), [0]

    def ready():
        clock[0] += 1
        return not 40 <= clock[0] < 90
    out, _ = await run(dut, x, lambda: True, ready)
    check(x, out)
