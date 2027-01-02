#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""What a driver gets when it reads the start bit back from the AXI GPIO.

    python3 old_packets.py              the read-back driver, 1024 samples a capture
    python3 old_packets.py --fixed      the package's own driver

Both run on the model in tests/fake_hw.py. The generator moves 10 MHz before every capture. Needs NumPy.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent / "tests"))
from fake_hw import Dma, Packetizer  # noqa: E402
from rfsocu_capture import Capture  # noqa: E402
from rfsocu_capture.driver import CONTROL, START  # noqa: E402
from rfsocu_capture.samples import FS, spectrum, tone  # noqa: E402


class Generator(Packetizer):
    """The packetizer with a signal generator in front of it instead of a counter."""
    mhz = 0.0

    def samples(self, n):
        x = 0.25 * 32768 * tone(self.mhz / FS, len(n), seed=self.packets)
        return np.stack([x.real, x.imag], axis=1).astype(np.int16)


class ReadsBack(Capture):
    def _start(self, beats):
        now = self.gpio.read(CONTROL) & START   # an AXI GPIO answers 0 here, always
        self.gpio.write(CONTROL, now | beats)
        self.gpio.write(CONTROL, (now ^ START) | beats)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--fixed", action="store_true")
    a = ap.parse_args()
    gen = Generator()
    cap = (Capture if a.fixed else ReadsBack)(gen, Dma(gen), lambda shape, dtype: np.zeros(shape, dtype))
    print("capture   generator at   strongest line at")
    for k in range(1, 9):
        gen.mhz = 10.0 * k
        f, y = spectrum(cap.capture(1024))
        print(f"{k:7d}   {gen.mhz:+8.1f} MHz   {f[np.argmax(y)] * FS:+13.1f} MHz")
    print(f"packets started: {gen.packets}, still in the FIFO: {len(gen.pending)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
