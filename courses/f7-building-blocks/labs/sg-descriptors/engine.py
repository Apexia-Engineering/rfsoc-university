# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""A software model of the S2MM side of AMD's AXI DMA in scatter-gather mode.

It does to memory what PG021 says the hardware does: fetch the descriptor at CURDESC, fill its
buffer from the stream, write its status word, follow the pointer, and stop at TAILDESC. It models
what software sees, not clocks.

Descriptor layout, one every 64 bytes (PG021):
    0x00 next descriptor    0x08 buffer address    0x18 control    0x1C status
    control  bits 25:0 buffer length
    status   bits 25:0 bytes received, 26 end of packet, 27 start of packet, 28 internal error,
             31 complete
"""
from __future__ import annotations

import struct

NEXT, BUFFER, CONTROL, STATUS = 0x00, 0x08, 0x18, 0x1C
LENGTH_MASK = (1 << 26) - 1
EOF_BIT, SOF_BIT, INT_ERR_BIT, COMPLETE_BIT = 1 << 26, 1 << 27, 1 << 28, 1 << 31


class Memory:
    """A piece of DDR that starts at `base`. Everything in it starts as 0xEE."""

    def __init__(self, base: int, size: int):
        self.base, self.data = base, bytearray(b"\xEE" * size)

    def read(self, addr: int, n: int) -> bytes:
        return bytes(self.data[addr - self.base : addr - self.base + n])

    def write(self, addr: int, data: bytes) -> None:
        assert self.base <= addr and addr + len(data) <= self.base + len(self.data), f"0x{addr:X} is outside memory"
        self.data[addr - self.base : addr - self.base + len(data)] = data

    def u32(self, addr: int) -> int:
        return struct.unpack("<I", self.read(addr, 4))[0]

    def u64(self, addr: int) -> int:
        return struct.unpack("<Q", self.read(addr, 8))[0]

    def put32(self, addr: int, value: int) -> None:
        self.write(addr, struct.pack("<I", value))

    def put64(self, addr: int, value: int) -> None:
        self.write(addr, struct.pack("<Q", value))


class SgError(RuntimeError):
    """The engine halted. The text says which status bit it would set."""


class Engine:
    def __init__(self, mem: Memory, curdesc: int):
        self.mem, self.at, self.tail, self.idle = mem, curdesc, None, False

    def start(self, taildesc: int) -> None:
        """Writing TAILDESC starts the engine, or lets it go on after it has caught up."""
        self.tail, self.idle = taildesc, False

    def receive(self, packet: bytes) -> None:
        """Take one packet from the stream."""
        first, rest = True, packet
        while rest or first:
            if self.idle or self.tail is None:
                raise SgError("no descriptor left for this packet: the stream is stalled with tready low")
            d = self.at
            if d % 64:
                raise SgError(f"descriptor at 0x{d:X} is not on a 64-byte boundary")
            if self.mem.u32(d + STATUS) & COMPLETE_BIT:
                raise SgError(f"SGIntErr: descriptor 0x{d:X} is already complete, so it is stale")
            size = self.mem.u32(d + CONTROL) & LENGTH_MASK
            if size == 0:
                self.mem.put32(d + STATUS, INT_ERR_BIT)
                raise SgError(f"DMAIntErr: descriptor 0x{d:X} has a buffer length of 0")
            part, rest = rest[:size], rest[size:]
            self.mem.write(self.mem.u64(d + BUFFER), part)
            self.mem.put32(d + STATUS, COMPLETE_BIT | len(part) | (SOF_BIT if first else 0) | (0 if rest else EOF_BIT))
            first = False
            self.idle = d == self.tail
            self.at = self.mem.u64(d + NEXT)
