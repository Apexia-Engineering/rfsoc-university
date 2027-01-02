# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The cache care that a DMA driver has to take when the DMA is not coherent.

Each function is right except for one missing line: a cpu.flush(at, n) or a cpu.invalidate(at, n).
"""
from __future__ import annotations

from soc import Cpu, Dma


def send(cpu: Cpu, dma: Dma, at: int, n: int) -> bytes:
    """Memory to stream: the CPU has filled a buffer, now the DMA reads it."""
    # Your line here
    return dma.from_memory(at, n)


def start_receive(cpu: Cpu, at: int, n: int) -> None:
    """Stream to memory, before the DMA starts."""
    # Your line here


def finish_receive(cpu: Cpu, at: int, n: int) -> bytes:
    """Stream to memory, after the DMA says it is done."""
    # Your line here
    return cpu.read(at, n)
