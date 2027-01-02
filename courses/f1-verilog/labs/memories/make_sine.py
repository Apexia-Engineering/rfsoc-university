#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Write sine.mem for sine_rom: one period, one four-digit hex word per line.

    python3 make_sine.py 1024 > sine.mem
"""
import sys

import numpy as np


def table(depth: int) -> np.ndarray:
    """One sine period as signed Q1.15. 32767, not 32768: +1.0 does not exist in this format."""
    return np.round(32767 * np.sin(2 * np.pi * np.arange(depth) / depth)).astype(int)


if __name__ == "__main__":
    for v in table(int(sys.argv[1]) if len(sys.argv) > 1 else 1024):
        print(f"{v & 0xFFFF:04x}")
