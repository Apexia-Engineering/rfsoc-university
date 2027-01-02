# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The capstone's register map, and a driver that works through anything able to read and
write 32-bit words: PYNQ's MMIO, a cocotb bus, a socket.

    from pynq import MMIO
    spec = Spectrum(MMIO(base_address, 0x10000))
    avg = spec.measure(avg_log2=8)          # 4096 averaged powers, as uint64
"""
from __future__ import annotations

import time

import numpy as np

ID, CTRL, AVG_LOG2, STATUS, FRAMES, PEAK_BIN = 0x00, 0x04, 0x08, 0x0C, 0x10, 0x14
POWER = 0x1000
ID_VALUE = 0x53504543                       # "SPEC"
CTRL_START, CTRL_RESET = 1 << 0, 1 << 1
STATUS_BUSY, STATUS_DONE, STATUS_OVERFLOW, STATUS_GAP = (1 << b for b in range(4))
NFFT = 4096
AVG_LOG2_MAX = 16
POWER_FRAC = 16                             # averaged power is unsigned Q48.16


def words_to_power(words) -> np.ndarray:
    """32-bit words in address order -> uint64 powers. The low word comes first."""
    w = np.asarray(words, dtype=np.uint64)
    return w[0::2] | (w[1::2] << np.uint64(32))


def power_to_words(power) -> np.ndarray:
    """uint64 powers -> the 32-bit words the register window holds."""
    p = np.asarray(power, dtype=np.uint64)
    return np.stack([p & np.uint64(0xFFFFFFFF), p >> np.uint64(32)], axis=1).ravel().astype(np.uint32)


class Spectrum:
    """`bus` needs read(offset) -> int and write(offset, int). If it also has `array`, a view of
    the whole window as 32-bit words (PYNQ's MMIO does), the spectrum is read through that."""

    def __init__(self, bus, n: int = NFFT):
        self.bus, self.n = bus, n
        got = bus.read(ID)
        if got != ID_VALUE:
            raise RuntimeError(f"ID reads 0x{got:08X}, not 0x{ID_VALUE:08X}: wrong address, "
                               "wrong bitstream, or the core has no clock")

    def reset(self) -> None:
        self.bus.write(CTRL, CTRL_RESET)

    def start(self, avg_log2: int) -> None:
        if not 0 <= avg_log2 <= AVG_LOG2_MAX:
            raise ValueError("avg_log2 is 0 to 16")
        self.bus.write(AVG_LOG2, avg_log2)
        self.bus.write(CTRL, CTRL_START)

    def status(self) -> int:
        return self.bus.read(STATUS)

    def wait(self, timeout_s: float = 5.0) -> None:
        end = time.monotonic() + timeout_s
        while not self.status() & STATUS_DONE:
            if time.monotonic() > end:
                raise TimeoutError(f"no result after {timeout_s} s: STATUS 0x{self.status():X}, "
                                   f"FRAMES {self.bus.read(FRAMES)}. FRAMES stuck at 0 means no "
                                   "samples are arriving")

    def power(self) -> np.ndarray:
        """The averaged power of the last finished run, bin 0 first. Call after wait()."""
        first, count = POWER // 4, 2 * self.n
        if hasattr(self.bus, "array"):
            # tolist() makes one aligned 32-bit read per word. A block copy may use wider reads,
            # which a register window does not promise to support.
            return words_to_power(self.bus.array[first:first + count].tolist())
        return words_to_power([self.bus.read(POWER + 4 * i) for i in range(count)])

    def measure(self, avg_log2: int = 8, timeout_s: float = 5.0) -> np.ndarray:
        self.start(avg_log2)
        self.wait(timeout_s)
        return self.power()

    def soak(self, seconds: float = 60.0, avg_log2: int = 8) -> tuple[int, float, int]:
        """Acceptance test 6: runs back to back for `seconds`. Returns (runs, seconds, STATUS)."""
        self.reset()
        runs, begin = 0, time.monotonic()
        while (elapsed := time.monotonic() - begin) < seconds:
            self.start(avg_log2)
            self.wait()
            runs += 1
        return runs, elapsed, self.status()
