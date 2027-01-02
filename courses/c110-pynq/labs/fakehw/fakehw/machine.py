# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""One fake board: a bus and a DRAM. The newest one is active, as PYNQ has one active device."""
from __future__ import annotations

from .bus import Bus
from .memory import Buffer, Dram


class Machine:
    _active: "Machine | None" = None

    def __init__(self, budget: int = 50_000, dram_size: int = 1 << 20, fill: int = 0):
        self.bus = Bus(budget)
        self.dram = Dram(size=dram_size, fill=fill)
        Machine._active = self

    @classmethod
    def active(cls) -> "Machine":
        if cls._active is None:
            cls._active = cls()
        return cls._active


def allocate(shape, dtype="u4", target=None, cacheable: int = 0) -> Buffer:
    """pynq.allocate: the same default dtype, and uncached unless you ask."""
    return (target or Machine.active()).dram.allocate(shape, dtype, cacheable)
