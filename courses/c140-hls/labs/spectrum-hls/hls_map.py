# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The capstone's register map on top of the one Vitis HLS generates.

Vitis HLS decides what sits at the first offsets of an AXI4-Lite port: start and done at 0x00,
interrupts at 0x04 to 0x0C. So the capstone's ID register cannot be at 0x00 in an HLS kernel.
CapstoneMap stands in between: it takes reads and writes at the capstone's offsets and turns them
into reads and writes at the kernel's. The driver in capstone/model/regs.py does not notice.

    from pynq import MMIO
    import regs
    spec = regs.Spectrum(CapstoneMap(MMIO(address, 0x10000)))
    avg = spec.measure(avg_log2=8)
"""
from __future__ import annotations

import time

# The kernel's map. The offsets are the ones asked for in spectrum_hls.cpp; the file that Vitis HLS
# writes, xspectrum_hls_hw.h, has the last word.
AP_CTRL = 0x00
AP_START, AP_DONE, AP_IDLE, AP_READY = (1 << b for b in range(4))
AVG_LOG2, CLEAR = 0x10, 0x18
ID, SEEN, FRAMES, PEAK_BIN = 0x20, 0x30, 0x40, 0x50
POWER = 0x8000
POWER_BYTES = 4096 * 8

# The capstone's map, as in capstone/model/regs.py.
C_ID, C_CTRL, C_AVG_LOG2, C_STATUS, C_FRAMES, C_PEAK_BIN, C_POWER = 0x00, 0x04, 0x08, 0x0C, 0x10, 0x14, 0x1000


class CapstoneMap:
    """`mmio` needs read(offset) and write(offset, value). If it has `array`, as PYNQ's MMIO does,
    the spectrum is read through that."""

    def __init__(self, mmio, timeout_s: float = 2.0):
        self.mmio, self.timeout_s = mmio, timeout_s
        self.avg_log2 = 0
        self.finished = False
        if hasattr(mmio, "array"):
            self.array = _Window(mmio)
        self.woken = False

    def _wake(self) -> None:
        """An output register of an HLS kernel reads 0 until the first call has ended. So before the first
        access, make one short call that only clears. It fills in the ID. Nothing touches the kernel before
        that, because a block whose clock is not running can hang the processor's bus."""
        if not self.woken:
            self.woken = True
            self._clear()

    def _resting(self) -> bool:
        ctrl = self.mmio.read(AP_CTRL)
        return bool(ctrl & AP_IDLE) and not ctrl & AP_START

    def _wait(self) -> None:
        end = time.monotonic() + self.timeout_s
        while not self._resting():
            if time.monotonic() > end:
                raise TimeoutError("the kernel is still busy. A run cannot be stopped: it ends when it has "
                                   "its samples, so if none arrive only a reset of the whole block helps")

    def _clear(self) -> None:
        self._wait()
        self.mmio.write(CLEAR, 1)
        self.mmio.write(AP_CTRL, AP_START)
        self._wait()
        self.mmio.write(CLEAR, 0)
        self.finished = False

    def read(self, offset: int) -> int:
        self._wake()
        if offset == C_STATUS:
            resting = self._resting()
            return int(not resting) | int(resting and self.finished) << 1 | (self.mmio.read(SEEN) & 3) << 2
        if C_POWER <= offset < C_POWER + POWER_BYTES:
            return self.mmio.read(offset - C_POWER + POWER)
        if offset == C_AVG_LOG2:
            return self.avg_log2
        direct = {C_ID: ID, C_FRAMES: FRAMES, C_PEAK_BIN: PEAK_BIN}
        return self.mmio.read(direct[offset]) if offset in direct else 0

    def write(self, offset: int, value: int) -> None:
        self._wake()
        if offset == C_AVG_LOG2:
            self.avg_log2 = min(value & 0x1F, 16)
        elif offset == C_CTRL and value & 2:
            self._clear()
        elif offset == C_CTRL and value & 1 and self._resting():     # ignored while busy
            self.mmio.write(AVG_LOG2, self.avg_log2)
            self.mmio.write(AP_CTRL, AP_START)
            self.finished = True                                     # once it rests again


class _Window:
    """A view of MMIO.array that starts at the capstone's offset 0. Only the spectrum moves."""

    def __init__(self, mmio):
        self._mmio = mmio

    def __getitem__(self, where: slice):
        shift = (POWER - C_POWER) // 4
        return self._mmio.array[where.start + shift : where.stop + shift]
