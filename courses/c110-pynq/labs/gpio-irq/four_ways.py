#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""One button, four combinations: level or edge capture, source cleared or not.

    make demo

The pins change at 200, 600 and 1100 µs of simulated time. Each line is one return of wait().
"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "fakehw"))
import fakehw as fh  # noqa: E402

DATA, GIER, ISR, IER = 0x000, 0x11C, 0x120, 0x128
GPIO, INTC = 0xA003_0000, 0xA002_0000


def run(edge: bool, clears: bool, most: int = 6) -> list[str]:
    m = fh.Machine(budget=100_000)
    gpio = m.bus.attach(GPIO, 0x1000, fh.AxiGpio(width=5))
    intc = m.bus.attach(INTC, 0x1000, fh.AxiIntc([lambda: gpio.irq], edge=int(edge)))
    regs = fh.MMIO(GPIO, 0x1000, m.bus)
    regs.write(IER, 1)
    regs.write(GIER, 1 << 31)
    pin = fh.Interrupt(intc, INTC, 0, patience=3000)
    for cycles, level in ((20_000, 1), (60_000, 0), (110_000, 1)):
        m.bus.after(cycles, lambda level=level: gpio.drive(level))
    lines = []

    async def go() -> None:
        for k in range(1, most + 1):
            try:
                await pin.wait()
            except fh.SimTimeout:
                lines.append("  and then it waits for ever")
                return
            status = regs.read(ISR)
            lines.append(f"  return {k}  {m.bus.now / 100:7.1f} us   ISR={status}  button={regs.read(DATA)}")
            if clears and status & 1:
                regs.write(ISR, 1)

    asyncio.run(go())
    return lines


if __name__ == "__main__":
    for edge in (False, True):
        for clears in (True, False):
            print(f"{'edge' if edge else 'level'} input, handler {'clears' if clears else 'does not clear'} the source")
            print("\n".join(run(edge, clears)))
