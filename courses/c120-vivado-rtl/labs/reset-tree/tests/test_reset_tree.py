# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""reset_tree: assertions on every edge of every reset, with three clocks that share nothing."""
from __future__ import annotations

from pathlib import Path

import cocotb
import pytest
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, RisingEdge, Timer
from cocotb.utils import get_sim_time

import rflab

LAB = Path(__file__).resolve().parent.parent
HOLD = 16
PERIOD_PS = {"axi": 10000, "rf": 3256, "dma": 3226}           # 100, 307.1 and 310 MHz
GOOD = {"axi": None, "rf": "rf_good", "dma": "dma_locked"}


def now() -> int:
    return round(get_sim_time("ps"))


class Watch:
    """Checks each aresetn all the time: it may only rise together with an edge of its own clock."""

    def __init__(self, dut):
        self.dut, self.edge, self.clocks = dut, {}, {}
        self.rose_at, self.fell, self.errors = {}, {}, []         # rose_at: own clock edges counted so far
        for d in PERIOD_PS:
            self.edge[d], self.clocks[d] = None, 0
            cocotb.start_soon(self.clock(d))
            cocotb.start_soon(self.rises(d))
            cocotb.start_soon(self.falls(d))

    async def clock(self, d):
        while True:
            await RisingEdge(getattr(self.dut, f"{d}_clk"))
            self.edge[d] = now()
            self.clocks[d] += 1

    async def rises(self, d):
        sig = getattr(self.dut, f"{d}_aresetn")
        while True:
            await RisingEdge(sig)
            self.rose_at[d] = self.clocks[d]
            if self.edge[d] is None:
                self.errors.append(f"{d}_aresetn rose, and {d}_clk has never ticked")
            elif now() != self.edge[d]:
                self.errors.append(f"{d}_aresetn rose {now() - self.edge[d]} ps after an edge of {d}_clk, not on it")

    async def falls(self, d):
        sig = getattr(self.dut, f"{d}_aresetn")
        while True:
            await FallingEdge(sig)
            self.fell[d] = now()

    def check(self):
        assert not self.errors, "; ".join(self.errors)


async def start(dut, running=("axi", "rf", "dma"), good=True):
    dut.ext_rst_n.value = 0
    for d in PERIOD_PS:
        getattr(dut, f"{d}_clk").value = 0
    dut.rf_good.value = dut.dma_locked.value = int(good)
    await Timer(1, unit="ns")
    w = Watch(dut)
    clocks = {d: cocotb.start_soon(run_clock(dut, d)) for d in running}
    await Timer(137, unit="ns")
    return w, clocks


async def run_clock(dut, d):
    half = PERIOD_PS[d] // 2
    await Timer({"axi": 400, "rf": 1100, "dma": 700}[d], unit="ps")
    await Clock(getattr(dut, f"{d}_clk"), 2 * half, unit="ps").start()


def level(dut, d):
    return int(getattr(dut, f"{d}_aresetn").value)


@cocotb.test()
async def each_rises_on_its_own_clock(dut):
    w, _ = await start(dut)
    for k in range(6):                                       # a different phase every time
        dut.ext_rst_n.value = 1
        begin = dict(w.clocks)
        await Timer(600_000, unit="ps")
        for d in PERIOD_PS:
            assert level(dut, d) == 1, f"{d}_aresetn is still low"
            waited = w.rose_at[d] - begin[d]
            assert waited >= HOLD, f"{d}_aresetn rose after {waited} clocks, expected {HOLD} or more"
        w.check()
        dut.ext_rst_n.value = 0
        await Timer(1, unit="ps")
        for d in PERIOD_PS:
            assert level(dut, d) == 0, f"{d}_aresetn did not fall at once"
        await Timer(50_000 + 1_237 * k, unit="ps")


@cocotb.test()
async def no_clock_means_reset(dut):
    """Before the clock chips are set up, rf_clk does not run. Its domain must wait for it."""
    w, _ = await start(dut, running=("axi", "dma"), good=False)
    dut.ext_rst_n.value = 1
    dut.dma_locked.value = 1
    await Timer(1000, unit="ns")
    assert level(dut, "axi") == 1 and level(dut, "dma") == 1
    assert level(dut, "rf") == 0, "rf_aresetn is high, and rf_clk has never ticked"
    cocotb.start_soon(run_clock(dut, "rf"))
    await Timer(200, unit="ns")
    assert level(dut, "rf") == 0, "rf_aresetn is high before rf_good"
    dut.rf_good.value = 1
    await Timer(300, unit="ns")
    assert level(dut, "rf") == 1
    w.check()


@cocotb.test()
async def one_domain_at_a_time(dut):
    """The MMCM loses lock. Only the domain it clocks may go into reset."""
    w, _ = await start(dut)
    dut.ext_rst_n.value = 1
    await Timer(600, unit="ns")
    w.fell.clear()
    dut.dma_locked.value = 0
    await Timer(1, unit="ps")
    assert level(dut, "dma") == 0, "dma_aresetn stays high after its MMCM lost lock"
    await Timer(100, unit="ns")
    assert set(w.fell) == {"dma"}, f"these resets fell: {sorted(w.fell)}"
    dut.dma_locked.value = 1
    await Timer(300, unit="ns")
    assert level(dut, "dma") == 1
    w.check()


@pytest.mark.parametrize("hdl", rflab.languages())
def test_reset_tree(hdl):
    rflab.run(LAB, hdl, ["reset_bridge", "reset_tree"], "reset_tree", "test_reset_tree", {"HOLD": HOLD})
