#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Use the module 3 design from PYNQ. On the board:

    sudo -E python3 bram_share.py            (from a shell where the PYNQ environment is active)
    sudo -E python3 bram_share.py --loaded   the same without loading the design again, which would
                                             disarm an ILA that waits for this run (module 4)
"""
import sys
import time

import numpy as np

GPIO, BRAM = 0xA000_0000, 0xA001_0000  # where system.tcl put them
CTRL, STATUS = 0x0, 0x8  # AXI GPIO, channel 1 and channel 2
WORDS = 1024


class BramShare:
    def __init__(self, gpio, bram, timeout: float = 1.0):
        self.gpio, self.timeout = gpio, timeout
        self.buf_in, self.buf_out = bram.array[:WORDS], bram.array[WORDS : 2 * WORDS]

    def conjugate(self, x: np.ndarray) -> tuple[np.ndarray, int]:
        """Send 1,024 complex samples in -1 to 1, get their conjugates and the clocks it took."""
        iq = np.stack([x.real, x.imag], axis=1)
        words = np.clip(np.round(iq * 32768), -32768, 32767).astype("<i2").reshape(-1).view("<u4")
        self.buf_in[:] = words
        self.gpio.write(CTRL, 0)
        self.gpio.write(CTRL, 1)  # a run starts when bit 0 goes from 0 to 1
        t0 = time.monotonic()
        while not self.gpio.read(STATUS) & 2:
            if time.monotonic() - t0 > self.timeout:
                raise TimeoutError(f"not done after {self.timeout} s, status {self.gpio.read(STATUS):08X}")
        iq = np.array(self.buf_out, dtype="<u4").view("<i2").reshape(-1, 2) / 32768
        return iq[:, 0] + 1j * iq[:, 1], self.gpio.read(STATUS) >> 16


def main() -> None:
    from pynq import MMIO, Overlay

    Overlay("bram_share_top.bit", download="--loaded" not in sys.argv)
    design = BramShare(MMIO(GPIO, 0x1000), MMIO(BRAM, 0x2000))
    x = 0.5 * np.exp(2j * np.pi * 100 * np.arange(WORDS) / WORDS)
    y, clocks = design.conjugate(x)
    print(f"{clocks} clocks, largest error {np.abs(y - np.conj(x)).max():.6f}")
    print(f"peak in bin {np.abs(np.fft.fft(y)).argmax()}, sent in bin 100")


if __name__ == "__main__":
    main()
