# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""A receive-only DMA driver with the calls of pynq.lib.DMA, for labs that sit on top of one."""
from __future__ import annotations

from .driver import DefaultIP


class _RecvChannel:
    def __init__(self, ip: "DMA", max_size: int, align: int):
        self._ip, self._max, self._align = ip, max_size, align
        self._buf = None
        self._first = True
        self.transferred = 0
        self.start()

    def _status(self) -> int:
        return self._ip.read(0x34)

    running = property(lambda self: not self._status() & 1)
    idle = property(lambda self: bool(self._status() & 2))
    error = property(lambda self: bool(self._status() & 0x70))

    def start(self) -> None:
        self._ip.write(0x30, 1)
        while not self.running:
            pass
        self._first = True

    def transfer(self, array, start: int = 0, nbytes: int = 0) -> None:
        if not self.running:
            raise RuntimeError("DMA channel not started")
        if not self.idle and not self._first:
            raise RuntimeError("DMA channel not idle")
        nbytes = nbytes or array.nbytes - start
        if nbytes > self._max:
            raise ValueError(f"Transfer size is {nbytes} bytes, which exceeds the maximum DMA buffer size {self._max}.")
        address = array.physical_address + start
        if address % self._align:
            raise RuntimeError(
                f"DMA does not support unaligned transfers; Starting address must be aligned to {self._align} bytes."
            )
        self.transferred = 0
        self._ip.write(0x48, address & 0xFFFFFFFF)
        self._ip.write(0x4C, address >> 32)
        self._ip.write(0x58, nbytes)
        self._buf, self._first = array, False

    def wait(self) -> None:
        if not self.running:
            raise RuntimeError("DMA channel not started")
        while not self.idle:
            if self.error:
                raise RuntimeError(f"DMA error, status 0x{self._status():08X}")
        self._buf.invalidate()
        self.transferred = self._ip.read(0x58)
        self._buf = None


class DMA(DefaultIP):
    """recvchannel.transfer(buf), recvchannel.wait(), recvchannel.transferred."""

    bindto = ["xilinx.com:ip:axi_dma:7.1"]

    def __init__(self, description: dict):
        super().__init__(description)
        p = description.get("parameters", {})
        self.buffer_max_size = (1 << int(p.get("c_sg_length_width", 26))) - 1
        self.sendchannel = None
        self.recvchannel = _RecvChannel(self, self.buffer_max_size, int(p.get("c_m_axi_s2mm_data_width", 128)) // 8)
