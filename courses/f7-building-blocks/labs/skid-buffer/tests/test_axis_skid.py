# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F7 module 8: a skid buffer must lose nothing, repeat nothing, and keep up."""
from __future__ import annotations

import random
from pathlib import Path

import cocotb
import pytest
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, ReadOnly, RisingEdge

import f7lab
from axi_bfm import AxiStreamSink, AxiStreamSource, reset

LAB = Path(__file__).resolve().parent.parent


async def start(dut):
    cocotb.start_soon(Clock(dut.aclk, 10, unit="ns").start())
    source, sink = AxiStreamSource(dut, "s_axis", dut.aclk), AxiStreamSink(dut, "m_axis", dut.aclk)
    await reset(dut)
    return source, sink


def compare(got: list[tuple[int, int]], sent: list[int], ends: set[int] | None = None) -> None:
    """Say which beat went wrong first, and how. `ends` holds the numbers of the beats with TLAST."""
    ends = ends or {len(sent) - 1}
    for i, ((data, last), want) in enumerate(zip(got, sent)):
        if data != want:
            kind = "lost" if data in sent[i + 1 : i + 4] else "repeated" if data in sent[:i] else "changed"
            raise AssertionError(f"beat {i}: got 0x{data:08X}, expected 0x{want:08X} (a beat was {kind})")
        assert last == (i in ends), f"beat {i}: tlast = {last}, and it went in with {int(i in ends)}"
    assert len(got) == len(sent), f"{len(got)} beats came out, {len(sent)} went in"


@cocotb.test()
async def one_stall(dut):
    """The sink stops for three clocks in the middle of a stream that never pauses."""
    source, sink = await start(dut)
    sent = [0xA0 + i for i in range(12)]
    cocotb.start_soon(source.send(sent))
    for _ in range(6):
        await RisingEdge(dut.aclk)
    sink.stall = 1.0
    for _ in range(3):
        await RisingEdge(dut.aclk)
    sink.stall = 0.0
    for _ in range(40):
        await RisingEdge(dut.aclk)
    compare(sink.beats, sent)


@cocotb.test()
async def random_stalls(dut):
    """5,000 beats in short packets, with gaps and stalls of every kind."""
    source, sink = await start(dut)
    rng = random.Random(7)
    sent = [rng.getrandbits(32) for _ in range(5000)]
    source.gap, sink.stall = 0.3, 0.4
    at, ends = 0, set()
    while at < len(sent):
        packet = sent[at : at + rng.randrange(1, 6)]
        await source.send(packet)
        at += len(packet)
        ends.add(at - 1)
    for _ in range(50):
        await RisingEdge(dut.aclk)
    compare(sink.beats, sent, ends)


@cocotb.test()
async def full_speed(dut):
    """With nobody stalling, 1,000 beats take 1,000 clocks plus a few to get started."""
    source, sink = await start(dut)
    task = cocotb.start_soon(source.send(list(range(1000))))
    clocks = 0
    while len(sink.beats) < 1000:
        await RisingEdge(dut.aclk)
        clocks += 1
        assert clocks < 2000, f"only {len(sink.beats)} beats in {clocks} clocks"
    await task
    assert clocks <= 1005, f"1,000 beats took {clocks} clocks: the buffer does not reach one beat per clock"


@cocotb.test()
async def ready_is_registered(dut):
    """Changing m_axis_tready in the middle of a clock must not move s_axis_tready."""
    source, sink = await start(dut)
    sink.task.cancel()
    dut.m_axis_tready.value = 1
    cocotb.start_soon(source.send(list(range(40))))
    for k in range(30):
        await RisingEdge(dut.aclk)
        await ReadOnly()
        before = int(dut.s_axis_tready.value)
        await FallingEdge(dut.aclk)
        dut.m_axis_tready.value = k % 3 != 0
        await ReadOnly()
        after = int(dut.s_axis_tready.value)
        assert before == after, "s_axis_tready followed m_axis_tready with no clock edge: that path is combinational"


@pytest.mark.parametrize("hdl", f7lab.languages())
def test_axis_skid(hdl: str) -> None:
    f7lab.run(LAB, hdl, ["axis_skid"], "axis_skid", "test_axis_skid")
