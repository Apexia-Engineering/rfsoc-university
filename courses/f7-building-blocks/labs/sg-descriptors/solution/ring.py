# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The software half of scatter-gather: lay out a ring of descriptors, and read back what arrived."""
from __future__ import annotations

from engine import BUFFER, COMPLETE_BIT, CONTROL, EOF_BIT, LENGTH_MASK, NEXT, SOF_BIT, STATUS, Memory

DESC = 64  # bytes from one descriptor to the next


def build_ring(mem: Memory, base: int, buffers: list[int], size: int) -> int:
    """Write one descriptor per buffer, each pointing to the next and the last to the first.

    Returns the address of the last one, which is what goes into TAILDESC.
    """
    n = len(buffers)
    for i, buf in enumerate(buffers):
        d = base + i * DESC
        mem.write(d, bytes(DESC))  # clears the status and every reserved word
        mem.put64(d + NEXT, base + (i + 1) % n * DESC)
        mem.put64(d + BUFFER, buf)
        mem.put32(d + CONTROL, size)
    return base + (n - 1) * DESC


def packets(mem: Memory, base: int, n: int) -> list[bytes]:
    """Walk the ring once from `base` and return every complete packet in it, in order."""
    out, parts = [], None
    for i in range(n):
        d = base + i * DESC
        status = mem.u32(d + STATUS)
        if not status & COMPLETE_BIT:
            break
        if status & SOF_BIT:
            parts = b""
        if parts is not None:
            parts += mem.read(mem.u64(d + BUFFER), status & LENGTH_MASK)
            if status & EOF_BIT:
                out.append(parts)
                parts = None
    return out


def recycle(mem: Memory, desc: int) -> None:
    """Give one descriptor back to the engine: its status must read 0 again."""
    mem.put32(desc + STATUS, 0)
