# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""A model of the hardware behind the driver: the packetizer's two words and an AXI DMA S2MM channel.

The control word sits behind an AXI GPIO with All Outputs set, and PG144 says that such bits always
read as zero. So reading it back tells a driver nothing, and the packetizer shows the start bit it
saw in bit 28 of its status.

The DMA follows PG021's description of the direct register mode: a transfer ends at TLAST or not at
all, S2MM_LENGTH then reads the bytes that arrived, and a packet longer than the buffer sets
DMAIntErr and halts the channel. RecvChannel does what PYNQ's _SDMAChannel does, in the same order.
"""
from __future__ import annotations

import numpy as np

BEAT = 16                                       # bytes


class Packetizer:
    """`fault`: early, late, never, silent, stalls, dead, lost, gap. None is a working packetizer.

    A packet is over before the driver's next register write, as it is for every capture of less than
    a few thousand samples. Samples are numbered by time: each register write costs GAP of them."""

    GAP = 3072                                  # 10 us at 307.2 MSPS

    def __init__(self, fault=None):
        self.fault, self.control, self.packets = fault, 0, 0
        self._status = 0
        self.dma = None
        self.next = 0                           # a running sample number, so a hole is visible
        self.starts: list[int] = []             # the first sample number of every packet
        self.pending: list[tuple[np.ndarray, bool]] = []
        self.writes: list[int] = []

    @property
    def status(self):
        seen = 0 if self.fault == "dead" else self.control >> 31
        return self._status | seen << 28

    @status.setter
    def status(self, value):
        self._status = value & ~(1 << 28)

    def read(self, offset):
        return {0x0: 0, 0x8: self.status}[offset]

    def write(self, offset, value):
        assert offset == 0x0
        self.writes.append(value)
        self.next += self.GAP
        start = (value ^ self.control) >> 31
        self.control = value
        if start and not self.status >> 31 and value & 0xFFFFFF:
            self._packet(value & 0xFFFFFF)

    def _packet(self, beats):
        self.packets += 1
        if self.fault == "dead":                # no clock: the start is never seen
            return
        if self.fault == "silent":
            self.status = 1 << 31
            return
        if self.fault == "stalls":              # the samples stop half way
            self.status = 1 << 31 | beats // 2
            return
        count = {"early": beats // 2, "late": beats + 8}.get(self.fault, beats)
        self.starts.append(self.next)
        n = np.arange(self.next, self.next + 4 * count)
        self.next += 4 * count
        self.status = count | {"lost": 1 << 30, "gap": 1 << 29}.get(self.fault, 0)
        self.pending.append((self.samples(n), self.fault != "never"))
        self.dma.stream()

    def samples(self, n):
        """I counts up and Q counts down, so a sample says when it was taken."""
        return np.stack([n & 0x7FFF, -(n & 0x7FFF)], axis=1).astype(np.int16)


class Dma:
    """Registers of the S2MM channel, and the channel object PYNQ would build on them."""

    def __init__(self, source):
        self.source = source
        source.dma = self
        self._reset()
        self.recvchannel = RecvChannel(self)

    def _reset(self):
        self.cr, self.sr, self.length, self.buf, self.filled = 0x2, 0x1, 0, None, 0

    def read(self, offset):
        return {0x30: self.cr, 0x34: self.sr, 0x58: self.length}[offset]

    def write(self, offset, value):
        if offset == 0x30:
            if value & 0x4:
                self._reset()
                return
            self.cr = value
            self.sr = self.sr & ~1 if value & 1 else self.sr | 1
        elif offset == 0x58 and self.cr & 1:
            self.length, self.filled = value, 0
            self.sr &= ~0x2
            self.stream()

    def stream(self):
        """Move what the packetizer offers into memory, if a transfer is waiting for it."""
        while self.source.pending and self.buf is not None and not self.sr & 0x3:
            data, last = self.source.pending.pop(0)
            room = (self.length - self.filled) // 4
            taken = data[:room]
            at = self.filled // 4
            self.buf.reshape(-1, 2)[at:at + len(taken)] = taken
            self.filled += 4 * len(taken)
            if len(data) > room:
                self.sr = (self.sr | 0x10 | 0x1) & ~0x2     # DMAIntErr, halted
                self.cr &= ~1
            elif last:
                self.length, self.sr = self.filled, self.sr | 0x2


class RecvChannel:
    def __init__(self, dma):
        self.dma, self.transferred, self._first, self.invalidated = dma, 0, True, 0
        self.start()

    running = property(lambda s: not s.dma.read(0x34) & 1)
    idle = property(lambda s: bool(s.dma.read(0x34) & 2))
    error = property(lambda s: bool(s.dma.read(0x34) & 0x70))

    def start(self):
        self.dma.write(0x30, 0x1)
        self._first = True

    def transfer(self, buf):
        if not self.running:
            raise RuntimeError("DMA channel not started")
        if not self.idle and not self._first:
            raise RuntimeError("DMA channel not idle")
        self.dma.buf = buf
        self._first = False
        self.dma.write(0x58, buf.nbytes)

    def wait(self):
        if not self.running:
            raise RuntimeError("DMA channel not started")
        assert self.idle, "PYNQ's wait() would spin here for ever"
        self.invalidated += 1
        self.transferred = self.dma.read(0x58)
