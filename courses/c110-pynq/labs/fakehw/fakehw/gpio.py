# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""AXI GPIO, from AMD PG144."""
from __future__ import annotations

from .bus import Block

DATA, TRI, DATA2, TRI2 = 0x0, 0x4, 0x8, 0xC
GIER, ISR, IER = 0x11C, 0x120, 0x128


class AxiGpio(Block):
    """Two channels of up to 32 pins.

    - TRI bit 1 is an input, 0 an output. Reading an output bit of DATA returns 0.
    - Any change on an input pin sets that channel's bit in ISR.
    - ISR is toggle-on-write: writing 1 to a set bit clears it, writing 1 to a clear bit sets it.
    - Without the interrupt option, GIER, ISR and IER read 0 and ignore writes.
    """

    def __init__(self, width: int = 4, width2: int = 0, interrupt: bool = True, tri: int = 0xFFFFFFFF):
        self.masks = [(1 << width) - 1, (1 << width2) - 1]
        self.out = [0, 0]
        self.tri = [tri & self.masks[0], tri & self.masks[1]]
        self.pins = [0, 0]
        self.interrupt = interrupt
        self.gier = self.isr = self.ier = 0

    def drive(self, value: int, channel: int = 0) -> None:
        """The outside world changes the input pins."""
        value &= self.masks[channel]
        if (value ^ self.pins[channel]) & self.tri[channel]:
            self.isr |= 1 << channel
        self.pins[channel] = value

    @property
    def pads(self) -> int:
        """What an LED on channel 1 would show: driven outputs only."""
        return self.out[0] & ~self.tri[0] & self.masks[0]

    @property
    def irq(self) -> bool:
        return self.interrupt and bool(self.gier >> 31 and self.isr & self.ier)

    def read32(self, offset: int) -> int:
        if offset in (DATA, DATA2):
            ch = offset // 8
            return self.pins[ch] & self.tri[ch]
        if offset in (TRI, TRI2):
            return self.tri[offset // 8]
        if self.interrupt and offset in (GIER, ISR, IER):
            return {GIER: self.gier, ISR: self.isr, IER: self.ier}[offset]
        return 0

    def write32(self, offset: int, value: int) -> None:
        if offset in (DATA, DATA2):
            self.out[offset // 8] = value & self.masks[offset // 8]
        elif offset in (TRI, TRI2):
            self.tri[offset // 8] = value & self.masks[offset // 8]
        elif self.interrupt and offset == GIER:
            self.gier = value & 0x80000000
        elif self.interrupt and offset == IER:
            self.ier = value & 3
        elif self.interrupt and offset == ISR:
            self.isr ^= value & 3
