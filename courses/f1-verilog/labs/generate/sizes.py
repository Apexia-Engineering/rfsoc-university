#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Predict the flip-flops of an adder tree, then ask Yosys."""
from __future__ import annotations

import os
import sys
from math import log2
from pathlib import Path

LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB.parent))
import f1lab  # noqa: E402
import f1map  # noqa: E402


def predict(n: int, w: int) -> int:
    """Level l has N / 2**l registers of W + l bits. Then one valid bit per level."""
    levels = int(log2(n))
    return sum((n >> l) * (w + l) for l in range(1, levels + 1)) + levels


def main() -> int:
    os.chdir(LAB)
    path = f1lab.source(LAB, "adder_tree.sv")
    print(f"{'N':>3} {'W':>3} {'predicted':>10} {'flip-flops':>11} {'LUTs':>6}")
    for n, w in ((2, 12), (4, 12), (8, 12), (16, 12)):
        c = f1map.cells([path], "adder_tree", {"N": n, "W": w})
        if c is None:
            sys.exit("sizes: Yosys is not installed. In the course's virtual environment: pip install yowasp-yosys")
        print(f"{n:>3} {w:>3} {predict(n, w):>10} {f1map.flops(c):>11} {f1map.logic_luts(c):>6}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
