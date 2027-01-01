#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""First contact with the block design of build.tcl, on a board with PYNQ.

In a terminal of the board's JupyterLab, with blocks.bit and blocks.hwh in this folder:

    python3 check_blocks.py blocks.bit

The order is the point: one register, one memory, and only then the DMA. Each step uses nothing
that the steps before it have not shown to work.
"""
from __future__ import annotations

import sys
import time

BRAM_BASE, BRAM_SIZE = 0xA001_0000, 0x8000
PATTERNS = (0x0000_0000, 0xFFFF_FFFF, 0xA5A5_5A5A, 0x1234_5678)


def check_gpio(gpio) -> str:
    """Channel 1 drives the wires, channel 2 reads them back."""
    for p in PATTERNS:
        gpio.channel1.write(p, 0xFFFF_FFFF)
        got = gpio.channel2.read()
        if got != p:
            raise RuntimeError(f"gpio: wrote 0x{p:08X}, the wires read 0x{got:08X}")
    return f"gpio: {len(PATTERNS)} patterns, all back"


def check_bram(bram, size: int = BRAM_SIZE) -> str:
    """Write every word with its own address first, then read all. Writing and reading word by word
    would miss an address line that is stuck, because both would go to the same wrong place."""
    for at in range(0, size, 4):
        bram.write(at, 0xB000_0000 | at)
    for at in range(0, size, 4):
        got = bram.read(at)
        if got != 0xB000_0000 | at:
            raise RuntimeError(f"bram: offset 0x{at:04X} holds 0x{got:08X}, expected 0x{0xB000_0000 | at:08X}")
    return f"bram: {size // 4} words, each with its own address"


def check_dma(dma, allocate, nbytes: int = 1 << 20, timeout: float = 2.0) -> str:
    """Send a counter through the loopback. The receiver is armed first."""
    n = nbytes // 4
    tx, rx = allocate(n, "u4"), allocate(n, "u4")
    try:
        for i in range(0, n, 4096):
            tx[i : i + 4096] = range(i, min(n, i + 4096))
        rx[:] = 0xDEAD_BEEF
        tx.flush()  # or the DMA reads what was in the DDR before
        rx.flush()
        start = time.perf_counter()
        dma.recvchannel.transfer(rx)
        dma.sendchannel.transfer(tx)
        while not (dma.sendchannel.idle and dma.recvchannel.idle):
            if time.perf_counter() - start > timeout:
                raise RuntimeError(f"dma: not idle after {timeout} s. Did TLAST arrive? Read DMASR")
        took = time.perf_counter() - start
        dma.sendchannel.wait()
        dma.recvchannel.wait()
        rx.invalidate()  # or the processor reads what is in its cache
        wrong = [i for i in range(n) if rx[i] != i][:1]
        if wrong:
            raise RuntimeError(f"dma: word {wrong[0]} is 0x{int(rx[wrong[0]]):08X}, expected 0x{wrong[0]:08X}")
    finally:
        tx.freebuffer()
        rx.freebuffer()
    return f"dma: {nbytes} bytes there and back, {nbytes / took / 1e6:.0f} MB/s including the start from Python"


def main() -> None:
    from pynq import MMIO, Overlay, allocate

    ol = Overlay(sys.argv[1] if len(sys.argv) > 1 else "blocks.bit")
    print(check_gpio(ol.gpio))
    print(check_bram(MMIO(BRAM_BASE, BRAM_SIZE)))
    print(check_dma(ol.dma, lambda n, t: allocate(shape=(n,), dtype=t)))


if __name__ == "__main__":
    main()
