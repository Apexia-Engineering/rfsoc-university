#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Drive the module 2 design from PYNQ. On the board:

    python3 gpio_blinky.py         (as root, in PYNQ's environment: sudo -i, then cd /home/xilinx)
"""
import time

BASE = 0xA000_0000  # where build.tcl put the AXI GPIO
DATA, DATA2 = 0x0, 0x8  # PG144: channel 1 and channel 2. 0x4 and 0xC set the direction.


class Board:
    def __init__(self, mmio, clock=time.perf_counter, sleep=time.sleep):
        self.mmio, self.clock, self.sleep = mmio, clock, sleep

    def leds(self, pattern: int, brightness: int = 255, beat: bool = False) -> None:
        self.mmio.write(DATA, int(beat) << 16 | (brightness & 0xFF) << 8 | pattern & 0xF)

    def status(self) -> int:
        return self.mmio.read(DATA2)

    def switches(self) -> int:
        return self.status() & 0xF

    def buttons(self) -> int:
        return self.status() >> 4 & 0xF

    def clock_mhz(self, seconds: float = 5.0) -> float:
        """The real clock of the logic: its milliseconds against this processor's seconds."""
        t0, m0 = self.clock(), self.status() >> 8
        self.sleep(seconds)
        t1, m1 = self.clock(), self.status() >> 8
        return 100.0 * ((m1 - m0) % 2**24) / 1000 / (t1 - t0)


def main() -> None:
    from pynq import MMIO, Overlay

    Overlay("gpio_blinky_top.bit")
    b = Board(MMIO(BASE, 0x1000))
    print(f"the logic runs at {b.clock_mhz():.2f} MHz")
    b.leds(0b1110, brightness=255, beat=True)
    print(f"switches {b.switches():04b}, buttons {b.buttons():04b}")


if __name__ == "__main__":
    main()
