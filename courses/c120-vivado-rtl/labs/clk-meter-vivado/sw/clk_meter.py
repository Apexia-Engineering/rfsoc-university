#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Read the clock meter from PYNQ, and compare it with what PYNQ thinks pl_clk1 is. On the board:

    sudo -E python3 clk_meter.py                 (from a shell where the PYNQ environment is active)
    sudo -E python3 clk_meter.py 307.2 245.76    set pl_clk1 to these, one after the other
"""
import sys
import time

BASE, STATUS = 0xA000_0000, 0x8  # AXI GPIO, channel 2
GATE, REF_MHZ = 1_000_000, 100.0


def measure_mhz(mmio, sleep=time.sleep) -> float:
    first = mmio.read(STATUS)
    sleep(0.05)  # five gates of 10 ms
    second = mmio.read(STATUS)
    if first >> 24 == second >> 24:
        raise RuntimeError(f"the meter stands still at {second & 0xFFFFFF}: pl_clk1 or the 100 MHz clock is dead")
    return (second & 0xFFFFFF) / GATE * REF_MHZ


def main() -> None:
    from pynq import MMIO, Overlay
    from pynq.ps import Clocks

    Overlay("clk_meter_top.bit")
    mmio = MMIO(BASE, 0x1000)
    print(f"as built: PYNQ says {Clocks.fclk1_mhz:.6f} MHz, the meter says {measure_mhz(mmio):.4f} MHz")
    for want in map(float, sys.argv[1:]):
        Clocks.fclk1_mhz = want
        time.sleep(0.05)
        print(f"asked for {want}: PYNQ says {Clocks.fclk1_mhz:.6f} MHz, the meter says {measure_mhz(mmio):.4f} MHz")


if __name__ == "__main__":
    main()
