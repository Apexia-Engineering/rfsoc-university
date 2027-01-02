# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""A small AXI4-Lite master for cocotb. It drives and reads on falling edges."""
from __future__ import annotations

from cocotb.triggers import FallingEdge


class Bus:
    def __init__(self, dut, clock, prefix: str = "s_axi_"):
        self.clock = clock
        self.sig = lambda name: getattr(dut, prefix + name)
        for name in ("awvalid", "wvalid", "bready", "arvalid", "rready", "awaddr", "wdata", "wstrb", "araddr"):
            self.sig(name).value = 0

    async def _until(self, name: str, limit: int = 100) -> None:
        for _ in range(limit):
            if int(self.sig(name).value):
                return
            await FallingEdge(self.clock)
        raise AssertionError(f"{name} never came: the bus hangs")

    async def write(self, addr: int, data: int, strb: int = 0xF) -> None:
        s = self.sig
        await FallingEdge(self.clock)
        s("awaddr").value, s("wdata").value, s("wstrb").value = addr, data, strb
        s("awvalid").value, s("wvalid").value, s("bready").value = 1, 1, 1
        await FallingEdge(self.clock)       # ready was high before this edge: the slave takes both at once
        s("awvalid").value, s("wvalid").value = 0, 0
        await self._until("bvalid")
        await FallingEdge(self.clock)
        s("bready").value = 0

    async def read(self, addr: int) -> int:
        s = self.sig
        await FallingEdge(self.clock)
        s("araddr").value, s("arvalid").value, s("rready").value = addr, 1, 1
        await FallingEdge(self.clock)
        s("arvalid").value = 0
        await self._until("rvalid")
        data = int(s("rdata").value)
        await FallingEdge(self.clock)
        s("rready").value = 0
        return data
