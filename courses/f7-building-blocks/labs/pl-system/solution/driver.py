# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The software of the capture system: what a PYNQ or bare-metal driver would do."""
from __future__ import annotations

from dataclasses import dataclass

# axil_regs, at 0x0000
CTRL, LEN, STATUS, COUNT = 0x0004, 0x0008, 0x000C, 0x0010
# s2mm_dma, at 0x1000, with the offsets and bits of PG021
DMACR, DMASR, DA, LENGTH = 0x1030, 0x1034, 0x1048, 0x1058
RUN, RESET = 1 << 0, 1 << 2
HALTED, IDLE = 1 << 0, 1 << 1
ERRORS = {1 << 4: "internal error: the packet is longer than the buffer", 1 << 5: "slave error", 1 << 6: "decode error"}


class CaptureError(RuntimeError):
    """A capture that did not finish. The text says what DMASR showed."""


@dataclass
class Capture:
    nbytes: int  # what the DMA says arrived
    dropped: int  # beats lost in front of the DMA


async def capture(bus, addr: int, size: int, beats: int, gap: int = 0, polls: int = 2000) -> Capture:
    """Capture one packet of `beats` beats into the `size` bytes at `addr`.

    `bus` has two coroutines: value = await bus.peek(address) and await bus.poke(address, value).
    """
    # Start from a known state, whatever the last capture left behind.
    await bus.poke(CTRL, 0)
    await bus.poke(DMACR, RESET)
    for _ in range(polls):
        if not await bus.peek(DMACR) & RESET:
            break
    else:
        raise CaptureError("the DMA does not come out of reset: is a write still waiting for the memory?")
    await bus.poke(STATUS, 1)
    lost_before = await bus.peek(COUNT)

    # The receiver first, then the source. LENGTH starts the transfer, so it goes last.
    await bus.poke(LEN, beats)
    await bus.poke(DMACR, RUN)
    await bus.poke(DA, addr)
    await bus.poke(LENGTH, size)
    await bus.poke(CTRL, 1 | gap << 8)

    for _ in range(polls):
        status = await bus.peek(DMASR)
        if status & (IDLE | HALTED):
            break
    else:
        await bus.poke(CTRL, 0)
        raise CaptureError(f"timeout, DMASR = 0x{status:08X}: running, no error, not idle. TLAST never came")
    dropped = await bus.peek(COUNT) - lost_before
    await bus.poke(CTRL, 0)

    for bit, text in ERRORS.items():
        if status & bit:
            raise CaptureError(f"{text}, DMASR = 0x{status:08X}")
    return Capture(nbytes=await bus.peek(LENGTH), dropped=dropped)


def first_gap(samples: list[int]) -> int | None:
    """Index of the first sample that does not follow the one before it, or None."""
    for i in range(1, len(samples)):
        if samples[i] != samples[i - 1] + 1 & 0xFFFF:
            return i
    return None
