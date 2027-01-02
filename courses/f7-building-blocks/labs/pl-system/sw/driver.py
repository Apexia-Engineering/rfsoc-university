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
    # Your code, in this order:
    #   1. Stop the source (CTRL = 0). Reset the DMA with RESET in DMACR, and wait until that bit
    #      reads 0. Clear the drop flag (STATUS) and remember the drop count (COUNT).
    #   2. Write LEN, then start the DMA: RUN in DMACR, the address in DA, the size in LENGTH.
    #      LENGTH goes last, because writing it starts the transfer.
    #   3. Start the source: CTRL = 1, with the gap in bits 15 to 8.
    #   4. Read DMASR until IDLE or HALTED is set, but at most `polls` times. If it never comes,
    #      stop the source and raise CaptureError with the word "timeout" and the DMASR value.
    #   5. Stop the source. If DMASR has one of the ERRORS bits, raise CaptureError with its text.
    #   6. Return the received length (read LENGTH) and the number of beats dropped meanwhile.
    raise NotImplementedError("capture: your code here")


def first_gap(samples: list[int]) -> int | None:
    """Index of the first sample that does not follow the one before it, or None."""
    # Your code. Samples are 16 bits, so 0 follows 0xFFFF.
    raise NotImplementedError("first_gap: your code here")
