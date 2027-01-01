# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""AXI Interrupt Controller, from AMD DS747 and PG099, and a stand-in for pynq.Interrupt."""
from __future__ import annotations

import asyncio
from collections.abc import Callable

from .bus import MMIO, Block, SimTimeout

ISR, IPR, IER, IAR, SIE, CIE, IVR, MER = range(0x00, 0x20, 4)


class AxiIntc(Block):
    """Up to 32 inputs, each captured by level or by rising edge.

    - Level: a high input sets its ISR bit again as soon as it is acknowledged.
    - Edge: only a new rising edge sets the bit. A source that stays high never fires again.
    - IVR gives the lowest active, enabled input, or all ones when there is none.
    """

    def __init__(self, inputs: list[Callable[[], bool]], edge: int = 0):
        self.inputs, self.edge = inputs, edge
        self.isr = self.ier = self.mer = 0
        self._last = [False] * len(inputs)

    def sample(self) -> None:
        for n, source in enumerate(self.inputs):
            now = bool(source())
            if now and (not self._last[n] or not self.edge >> n & 1):
                self.isr |= 1 << n
            self._last[n] = now

    advance = lambda self, cycles: self.sample()  # noqa: E731

    @property
    def irq(self) -> bool:
        return self.mer & 3 == 3 and bool(self.isr & self.ier)

    def read32(self, offset: int) -> int:
        self.sample()
        active = self.isr & self.ier
        if offset == IVR:
            return (active & -active).bit_length() - 1 if active else 0xFFFFFFFF
        return {ISR: self.isr, IPR: active, IER: self.ier, MER: self.mer}.get(offset, 0)

    def write32(self, offset: int, value: int) -> None:
        if offset == IER:
            self.ier = value
        elif offset == IAR:
            self.isr &= ~value
        elif offset == SIE:
            self.ier |= value
        elif offset == CIE:
            self.ier &= ~value
        elif offset == MER:
            self.mer = value & 3 | self.mer & 2  # the hardware-enable bit cannot be cleared
        self.sample()


class Interrupt:
    """One input of the controller, waited for with the register sequence of pynq.Interrupt.

    `await pin.wait()` enables the input, sleeps until it is pending, then disables and
    acknowledges it in the controller. It does not clear the source: that is the driver's job.
    """

    IDLE_CYCLES = 100

    def __init__(self, intc: AxiIntc, base: int, number: int, patience: int = 20_000):
        self.intc, self.mmio, self.number = intc, MMIO(base, 32, intc.bus), number
        self.patience = patience
        self.count = 0

    async def wait(self) -> None:
        bit = 1 << self.number
        self.mmio.write(SIE, bit)
        self.mmio.write(MER, 3)
        for _ in range(self.patience):
            if self.intc.irq and self.intc.isr & self.intc.ier & bit:
                break
            self.intc.bus.tick(self.IDLE_CYCLES)
            await asyncio.sleep(0)
        else:
            raise SimTimeout(f"interrupt {self.number} did not come: on a board this await never returns")
        self.mmio.write(CIE, bit)
        self.mmio.write(IAR, bit)
        self.count += 1
