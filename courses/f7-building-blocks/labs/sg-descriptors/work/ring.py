# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The software half of scatter-gather: lay out a ring of descriptors, and read back what arrived."""
from __future__ import annotations

from engine import BUFFER, COMPLETE_BIT, CONTROL, EOF_BIT, LENGTH_MASK, NEXT, SOF_BIT, STATUS, Memory  # noqa: F401

DESC = 64  # bytes from one descriptor to the next


def build_ring(mem: Memory, base: int, buffers: list[int], size: int) -> int:
    """Write one descriptor per buffer, each pointing to the next and the last to the first.

    Returns the address of the last one, which is what goes into TAILDESC.

    mem.put64(address, value) and mem.put32(address, value) write words. Memory starts full of
    0xEE bytes, as real memory starts full of something, so clear what you do not set.
    """
    raise NotImplementedError("build_ring: your code here")


def packets(mem: Memory, base: int, n: int) -> list[bytes]:
    """Walk the ring once from `base` and return every complete packet in it, in order.

    A packet starts in a descriptor with SOF_BIT, may run over several, and ends in the one with
    EOF_BIT. Stop at the first descriptor the engine has not completed.
    """
    raise NotImplementedError("packets: your code here")


def recycle(mem: Memory, desc: int) -> None:
    """Give one descriptor back to the engine: its status must read 0 again."""
    raise NotImplementedError("recycle: your code here")
