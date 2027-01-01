# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""axis_framer, feeding the DMA model: every packet must fill its buffer exactly."""
from __future__ import annotations

import random
import sys
from pathlib import Path

import cocotb
import pytest
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, RisingEdge

import rflab

LAB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB))
import s2mm_model as dma  # noqa: E402

WIDTH = 32


async def packets(dut, beats, stall, count=4, seed=1, pause=0.0):
    """Run `count` transfers of `beats` beats. `stall`: how often the far side is not ready.
    `pause`: how often the source has nothing to offer. A beat once offered stays until it is taken."""
    rng = random.Random(seed)
    cocotb.start_soon(Clock(dut.aclk, 4, unit="ns").start())
    dut.aresetn.value, dut.s_axis_tvalid.value, dut.m_axis_tready.value = 0, 0, 0
    dut.beats_minus_1.value, dut.s_axis_tdata.value = beats - 1, 0
    for _ in range(3):
        await FallingEdge(dut.aclk)
    dut.aresetn.value = 1
    n, done, offered = 0, [], False
    d = dma.S2MM(beat_bytes=WIDTH // 8)
    d.run()
    d.start(beats * d.beat_bytes)
    for _ in range(40 * beats * count + 200):
        offered = offered or rng.random() >= pause
        dut.s_axis_tvalid.value, dut.s_axis_tdata.value = int(offered), n if offered else 0xBAD
        dut.m_axis_tready.value = int(d.ready and rng.random() > stall)
        await RisingEdge(dut.aclk)
        if offered and int(dut.s_axis_tready.value):
            offered = False
            d.beat(int(dut.m_axis_tdata.value).to_bytes(4, "little"), bool(int(dut.m_axis_tlast.value)))
            n += 1
        await FallingEdge(dut.aclk)
        if not d.busy:
            first = int.from_bytes(d.memory[:4], "little")
            assert d.status & dma.IDLE, (f"packet {len(done) + 1}: DMASR 0x{d.status:08X} after {n - sum(done)} beats. "
                                         + dma.explain(d.status, beats * d.beat_bytes, d.length))
            assert d.length == beats * d.beat_bytes, (
                f"packet {len(done) + 1}: TLAST came on beat {d.length // d.beat_bytes}, expected {beats}")
            assert first == sum(done), f"packet {len(done) + 1} starts with beat {first}, expected {sum(done)}"
            done.append(d.length // d.beat_bytes)
            if len(done) == count:
                return
            d.start(beats * d.beat_bytes)
    raise AssertionError(f"only {len(done)} of {count} transfers finished")


@cocotb.test()
async def no_stalls(dut):
    await packets(dut, 16, 0.0)


@cocotb.test()
async def with_stalls(dut):
    await packets(dut, 16, 0.4)


@cocotb.test()
async def with_pauses(dut):
    """Clocks without a beat must not count either, whoever caused them."""
    await packets(dut, 16, 0.2, pause=0.4)


@cocotb.test()
async def one_beat_packets(dut):
    await packets(dut, 1, 0.3)


@pytest.mark.parametrize("hdl", rflab.languages())
def test_axis_framer(hdl):
    rflab.run(LAB, hdl, ["axis_framer"], "axis_framer", "test_axis_framer", {"WIDTH": WIDTH})
