# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""AXI DMA in direct register mode (no scatter-gather), from AMD PG021."""
from __future__ import annotations

from collections import deque

from .bus import Block, FakeHardwareError
from .memory import Dram

DMACR, DMASR, ADDR, ADDR_MSB, LENGTH = 0x00, 0x04, 0x18, 0x1C, 0x28
MM2S, S2MM = 0x00, 0x30
RS, RESET, IOC_EN, ERR_EN = 1 << 0, 1 << 2, 1 << 12, 1 << 14
HALTED, IDLE, INT_ERR, SLV_ERR, DEC_ERR = 1 << 0, 1 << 1, 1 << 4, 1 << 5, 1 << 6
IOC_IRQ, ERR_IRQ = 1 << 12, 1 << 14


class Channel:
    """One direction. The status bits follow PG021; the fields that only scatter-gather uses read 0."""

    def __init__(self, dma: "AxiDma"):
        self.dma = dma
        self.reset()

    def reset(self) -> None:
        self.cr = 0
        self.sr = HALTED
        self.addr = 0
        self.length = 0
        self.busy = False
        self.moved = 0

    @property
    def irq(self) -> bool:
        return bool(self.cr & self.sr & (IOC_IRQ | ERR_IRQ))  # the enable and status bits line up

    def read(self, reg: int) -> int:
        if reg == DMACR:
            return self.cr | 0x10002  # bit 1 always reads 1; the interrupt threshold resets to 1
        return {DMASR: self.sr, ADDR: self.addr & 0xFFFFFFFF, ADDR_MSB: self.addr >> 32, LENGTH: self.length}.get(reg, 0)

    def write(self, reg: int, value: int) -> None:
        if reg == DMACR:
            if value & RESET:
                self.dma.reset()  # either channel's reset bit resets the whole engine
                return
            self.cr = value & (RS | IOC_EN | ERR_EN)
            if value & RS:
                self.sr &= ~HALTED
            else:
                self.busy = False
                self.sr = self.sr & ~IDLE | HALTED
        elif reg == DMASR:
            self.sr &= ~(value & (IOC_IRQ | ERR_IRQ))  # write 1 to clear
        elif reg == ADDR:
            self.addr = self.addr >> 32 << 32 | value
        elif reg == ADDR_MSB:
            self.addr = value << 32 | self.addr & 0xFFFFFFFF
        elif reg == LENGTH:
            value &= self.dma.max_bytes
            self.length = value
            if value and not self.sr & HALTED:
                if self.addr % self.dma.beat:
                    raise FakeHardwareError(
                        f"address 0x{self.addr:X} is not aligned to {self.dma.beat} bytes and the DMA has no "
                        "realignment engine: PG021 calls the result undefined"
                    )
                self.busy, self.moved = True, 0
                self.sr &= ~IDLE

    def finish(self) -> None:
        self.busy = False
        self.length = self.moved  # S2MM_LENGTH then holds the bytes really written
        self.sr |= IDLE | IOC_IRQ

    def fail(self, bit: int) -> None:
        """An error halts the channel: RS clears, Halted sets, and only a reset brings it back."""
        self.busy = False
        self.cr &= ~RS
        self.sr = self.sr & ~IDLE | bit | ERR_IRQ | HALTED


class AxiDma(Block):
    """A stream-to-memory (S2MM) and a memory-to-stream (MM2S) channel.

    Give the receive side data with feed(). What the S2MM channel does with a packet:

    - TLAST before LENGTH bytes: done early, and LENGTH then reads the shorter count.
    - TLAST exactly at LENGTH bytes: done.
    - No TLAST and the stream stops: never done. Busy, no error, no interrupt.
    - More than LENGTH bytes before TLAST: DMAIntErr, and the channel halts. This model drops the
      whole packet; on a board part of it can still be waiting in the stream.
    """

    def __init__(self, dram: Dram, data_width: int = 128, length_width: int = 26, loopback: bool = False):
        self.dram = dram
        self.beat = data_width // 8
        self.max_bytes = (1 << length_width) - 1
        self.loopback = loopback
        self.stream: deque[tuple[bytes, bool]] = deque()
        self.sent: list[bytes] = []
        self.mm2s, self.s2mm = Channel(self), Channel(self)

    def reset(self) -> None:
        """Both channels go back to their power-up state. Packets still upstream are not affected."""
        self.mm2s.reset()
        self.s2mm.reset()

    def feed(self, data, last: bool = True) -> None:
        """Queue one packet on the receive stream. last=False leaves TLAST out."""
        self.stream.append((bytes(memoryview(data).cast("B")) if not isinstance(data, bytes) else data, last))

    def read32(self, offset: int) -> int:
        return self.s2mm.read(offset - S2MM) if offset >= S2MM else self.mm2s.read(offset)

    def write32(self, offset: int, value: int) -> None:
        if offset >= S2MM:
            self.s2mm.write(offset - S2MM, value)
        else:
            self.mm2s.write(offset, value)

    def advance(self, cycles: int) -> None:
        room = cycles * self.beat  # one beat per fabric clock, the most an AXI stream can move
        self._send(room)
        self._receive(room)

    def _send(self, room: int) -> None:
        ch = self.mm2s
        if not ch.busy:
            return
        if not self.dram.contains(ch.addr, ch.length):
            return ch.fail(DEC_ERR)
        ch.moved += min(room, ch.length - ch.moved)
        if ch.moved == ch.length:
            data = self.dram.read(ch.addr, ch.length)
            self.sent.append(data)
            if self.loopback:
                self.feed(data)
            ch.finish()

    def _receive(self, room: int) -> None:
        ch = self.s2mm
        while ch.busy and room and self.stream:
            data, last = self.stream.popleft()
            take = data[:room]
            if ch.moved + len(take) > ch.length:
                return ch.fail(INT_ERR)
            if not self.dram.contains(ch.addr + ch.moved, len(take)):
                return ch.fail(DEC_ERR)
            self.dram.write(ch.addr + ch.moved, take)
            ch.moved += len(take)
            room -= len(take)
            if len(take) < len(data):
                self.stream.appendleft((data[len(take):], last))
            elif last:
                return ch.finish()
