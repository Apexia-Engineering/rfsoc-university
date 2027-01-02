# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The cache care that a DMA driver has to take when the DMA is not coherent."""
from __future__ import annotations

from soc import Cpu, Dma


def send(cpu: Cpu, dma: Dma, at: int, n: int) -> bytes:
    """Memory to stream: the CPU has filled a buffer, now the DMA reads it."""
    cpu.flush(at, n)  # what the CPU wrote may still be only in its cache
    return dma.from_memory(at, n)


def start_receive(cpu: Cpu, at: int, n: int) -> None:
    """Stream to memory, before the DMA starts."""
    cpu.invalidate(at, n)  # no dirty line may be left that could land on top of the new data


def finish_receive(cpu: Cpu, at: int, n: int) -> bytes:
    """Stream to memory, after the DMA says it is done."""
    cpu.invalidate(at, n)  # lines fetched while the DMA was running are old
    return cpu.read(at, n)
