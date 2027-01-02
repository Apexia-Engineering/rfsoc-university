# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""A register block to script, and a model of the base overlay's packet generator."""
from __future__ import annotations

from collections.abc import Callable

from .bus import Block


class RegBlock(Block):
    """Registers by offset. A register is an int (read/write storage) or a (read, write) pair of
    functions; use None for the half that does nothing. Offsets you leave out read 0."""

    def __init__(self, regs: dict[int, int | tuple[Callable | None, Callable | None]], decode: int | None = None):
        self.regs = dict(regs)
        self.decode = decode  # bytes the address decoder looks at; None means all of them

    def _at(self, offset: int) -> int:
        return offset % self.decode if self.decode else offset

    def read32(self, offset: int) -> int:
        reg = self.regs.get(self._at(offset), 0)
        if isinstance(reg, tuple):
            return reg[0]() if reg[0] else 0
        return reg

    def write32(self, offset: int, value: int) -> None:
        offset = self._at(offset)
        reg = self.regs.get(offset)
        if isinstance(reg, tuple):
            if reg[1]:
                reg[1](value)
        elif reg is not None:
            self.regs[offset] = value


class PacketGenerator(RegBlock):
    """The base overlay's packet generator, as its VHDL is written (RFSoC-PYNQ, boards/ip).

    0x00 packetsize in beats, 0x04 transfer: a rising edge sends one packet. 0x08 and 0x0C are
    spare registers: they store what you write and drive nothing. Only four address bits are
    decoded, so the block repeats every 16 bytes.
    """

    def __init__(self, send: Callable[[int], None]):
        super().__init__({0x0: 0, 0x4: 0, 0x8: 0, 0xC: 0}, decode=16)
        self.send = send
        self.packets = 0

    def write32(self, offset: int, value: int) -> None:
        was = self.regs[0x4] & 1
        super().write32(offset, value)
        if self.regs[0x4] & 1 and not was and self.regs[0x0]:
            self.packets += 1
            self.send(self.regs[0x0])
