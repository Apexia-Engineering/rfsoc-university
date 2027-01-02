# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F7 module 13: a logic analyzer must show what happened before the trigger, not only after."""
from __future__ import annotations

import os
from pathlib import Path

import cocotb
import pytest
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge

import f7lab

LAB = Path(__file__).resolve().parent.parent
DEPTH = 64
POS = int(os.environ.get("ILA_TRIG_POS", "16"))


async def start(dut, first: int = 0) -> None:
    """The probe is a counter, so every sample says when it was taken."""
    cocotb.start_soon(Clock(dut.clk, 10, unit="ns").start())
    dut.rst.value = 1
    dut.arm.value = 0
    dut.trig_value.value = 0
    dut.trig_mask.value = 0xFFFF
    dut.rd_addr.value = 0
    dut.probe.value = first

    async def count() -> None:
        n = first
        while True:
            await RisingEdge(dut.clk)
            n = n + 1 & 0xFFFF
            dut.probe.value = n

    for _ in range(3):
        await RisingEdge(dut.clk)
    dut.rst.value = 0
    cocotb.start_soon(count())
    await RisingEdge(dut.clk)


async def capture(dut, limit: int = 2000) -> list[int]:
    dut.arm.value = 1
    await RisingEdge(dut.clk)
    dut.arm.value = 0
    await RisingEdge(dut.clk)
    for _ in range(limit):
        await RisingEdge(dut.clk)
        if int(dut.done.value):
            break
    else:
        raise AssertionError(f"not done {limit} clocks after arming")
    out = []
    for i in range(DEPTH):
        dut.rd_addr.value = i
        await RisingEdge(dut.clk)
        await RisingEdge(dut.clk)
        out.append(int(dut.rd_data.value))
    return out


@cocotb.test()
async def trigger_sits_at_trig_pos(dut):
    await start(dut)
    dut.trig_value.value = 300
    got = await capture(dut)
    assert got[POS] == 300, f"the sample at position {POS} is {got[POS]}, expected the trigger, 300"
    assert got == list(range(300 - POS, 300 - POS + DEPTH)), "samples are missing or out of order"


@cocotb.test()
async def waits_until_the_past_is_full(dut):
    """The value comes up soon after arming and again one counter turn, 256 clocks, later. If the
    first one comes too early it has too little history in front of it, and the second one counts.
    The sweep goes across the clock in which the history is just complete."""
    await start(dut, first=0xFF00)
    dut.trig_mask.value = 0x00FF
    turns = set()
    for ahead in (4, *range(max(1, POS - 1), POS + 6)):
        base = int(dut.probe.value)
        dut.trig_value.value = base + ahead & 0xFF
        got = await capture(dut)
        assert got[POS] & 0xFF == base + ahead & 0xFF, f"value {ahead} clocks after arming: the trigger is not at position {POS}"
        assert got == [got[0] + i & 0xFFFF for i in range(DEPTH)], (
            f"value {ahead} clocks after arming: the capture contains samples from before the arming")
        turns.add((got[POS] - base & 0xFFFF) > 0xFF)
    assert POS == 0 or turns == {False, True}, "the sweep did not cross the limit"


@cocotb.test()
async def can_be_armed_again(dut):
    await start(dut)
    for want in (200, 900, 1700):
        dut.trig_value.value = want
        got = await capture(dut)
        assert got[POS] == want and got[-1] == want - POS + DEPTH - 1


@pytest.mark.parametrize("pos", [0, 16, 63])
@pytest.mark.parametrize("hdl", f7lab.languages())
def test_mini_ila(hdl: str, pos: int, monkeypatch) -> None:
    monkeypatch.setenv("ILA_TRIG_POS", str(pos))
    f7lab.run(LAB, hdl, ["mini_ila"], "mini_ila", "test_mini_ila", parameters={"TRIG_POS": pos})
