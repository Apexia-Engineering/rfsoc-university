# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Testbench parts: a clock and reset, an AXI4-Lite master and a stand-in for the RF-ADC.

Everything is driven on the falling edge and read on the falling edge, half a clock away from
the rising edge the core uses, so no test depends on the order of events at an edge.
"""
from __future__ import annotations

import cocotb
import numpy as np
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge

import regs

PERIOD_PS = 3256                            # 307.2 MHz is 3255.2 ps; an even number keeps the clock square


class Bench:
    def __init__(self, dut, n: int):
        self.dut, self.n = dut, n
        self.samples: list[int] = []        # words waiting to be sent, or None for a clock with no sample
        self.idle: int | None = None        # what the ADC sends when nothing is waiting

    async def start(self) -> None:
        d = self.dut
        for name in ("s_axis_tdata", "s_axis_tvalid", "overflow_in", "s_axi_awaddr", "s_axi_awprot",
                     "s_axi_awvalid", "s_axi_wdata", "s_axi_wstrb", "s_axi_wvalid", "s_axi_bready",
                     "s_axi_araddr", "s_axi_arprot", "s_axi_arvalid", "s_axi_rready"):
            getattr(d, name).value = 0
        d.aresetn.value = 0
        cocotb.start_soon(Clock(d.aclk, PERIOD_PS, unit="ps").start())
        cocotb.start_soon(self._adc())
        await self.clocks(5)
        d.aresetn.value = 1
        await self.clocks(3)

    async def clocks(self, count: int) -> None:
        for _ in range(count):
            await FallingEdge(self.dut.aclk)

    # ------------------------------------------------------------------ the ADC
    async def _adc(self) -> None:
        """One word per clock, and no notion of waiting, like the converter."""
        d = self.dut
        pending = self.samples
        while True:
            await FallingEdge(d.aclk)
            word = pending.pop() if pending else self.idle
            if word is None:
                d.s_axis_tvalid.value = 0
                d.s_axis_tdata.value = 0xDEADBEEF
            else:
                d.s_axis_tvalid.value = 1
                d.s_axis_tdata.value = word

    def send(self, i, q, gaps: dict[int, int] | None = None) -> None:
        """Queue samples. gaps {index: clocks} leaves that many empty clocks before a sample."""
        assert not self.samples, "the last samples are still going out"
        words = ((np.asarray(q) & 0xFFFF) << 16 | (np.asarray(i) & 0xFFFF)).tolist()
        if gaps:
            out = []
            for k, w in enumerate(words):
                out += [None] * gaps.get(k, 0) + [w]
            words = out
        self.samples.extend(reversed(words))

    # ----------------------------------------------------------------- AXI4-Lite
    async def write(self, addr: int, data: int, strb: int = 0xF, order: str = "together",
                    bready_after: int = 0) -> int:
        """order: together, addr_first or data_first. Returns BRESP."""
        d = self.dut

        async def channel(valid, ready, wait, **signals):
            await self.clocks(wait)
            for k, v in signals.items():
                getattr(d, k).value = v
            valid.value = 1
            while True:
                taken = int(ready.value)
                await FallingEdge(d.aclk)
                if taken:
                    break
            valid.value = 0

        await FallingEdge(d.aclk)
        tasks = [
            cocotb.start_soon(channel(d.s_axi_awvalid, d.s_axi_awready, 4 if order == "data_first" else 0,
                                      s_axi_awaddr=addr)),
            cocotb.start_soon(channel(d.s_axi_wvalid, d.s_axi_wready, 4 if order == "addr_first" else 0,
                                      s_axi_wdata=data, s_axi_wstrb=strb)),
        ]
        for t in tasks:
            await t
        for _ in range(20):
            if int(d.s_axi_bvalid.value):
                break
            await FallingEdge(d.aclk)
        assert int(d.s_axi_bvalid.value) == 1, f"no write response for 0x{addr:04X}"
        for _ in range(bready_after):
            await FallingEdge(d.aclk)
            assert int(d.s_axi_bvalid.value) == 1, "BVALID fell before BREADY"
        resp = int(d.s_axi_bresp.value)
        d.s_axi_bready.value = 1
        await FallingEdge(d.aclk)
        d.s_axi_bready.value = 0
        return resp

    async def read(self, addr: int, rready_after: int = 0) -> int:
        d = self.dut
        d.s_axi_araddr.value = addr
        d.s_axi_arvalid.value = 1
        while True:
            taken = int(d.s_axi_arready.value)
            await FallingEdge(d.aclk)
            if taken:
                break
        d.s_axi_arvalid.value = 0
        for _ in range(20):
            if int(d.s_axi_rvalid.value):
                break
            await FallingEdge(d.aclk)
        assert int(d.s_axi_rvalid.value) == 1, f"no read data for 0x{addr:04X}"
        for _ in range(rready_after):
            held = int(d.s_axi_rdata.value)
            await FallingEdge(d.aclk)
            assert int(d.s_axi_rvalid.value) == 1 and int(d.s_axi_rdata.value) == held, \
                "RDATA or RVALID changed before RREADY"
        assert int(d.s_axi_rresp.value) == 0
        data = int(d.s_axi_rdata.value)
        d.s_axi_rready.value = 1
        await FallingEdge(d.aclk)
        d.s_axi_rready.value = 0
        return data

    # --------------------------------------------------------------- the instrument
    async def start_run(self, k: int) -> None:
        await self.write(regs.AVG_LOG2, k)
        await self.write(regs.CTRL, regs.CTRL_START)

    async def until(self, signal, limit: int) -> int:
        """Clocks until a signal is high. A design that never gets there fails instead of hanging."""
        for clocks in range(limit):
            if int(signal.value):
                return clocks
            await FallingEdge(self.dut.aclk)
        raise AssertionError(f"{signal._name} still low after {limit} clocks")

    async def wait_done(self) -> int:
        """Wait for irq and return STATUS."""
        await self.until(self.dut.irq, len(self.samples) + 2 * self.n + 2000)
        return await self.read(regs.STATUS)

    async def power(self) -> np.ndarray:
        words = [await self.read(regs.POWER + 4 * k) for k in range(2 * self.n)]
        return regs.words_to_power(words)
