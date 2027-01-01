# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""make report: block RAM counts from Yosys beside the count by hand, and four RAMs that look alike.

Yosys runs once per row, so this takes a few minutes. ram_cleared is counted at 64 words, because a
synthesizer needs a very long time to build 1024 words out of flip-flops.
"""
import os
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB.parent))

import bram_count  # noqa: E402
import f7lab  # noqa: E402

SIZES = [(10, 32), (10, 36), (10, 37), (11, 18), (9, 72), (11, 32)]

if __name__ == "__main__":
    os.environ.setdefault("F7_SRC", "solution")
    rows = []
    for aw, w in SIZES:
        r = f7lab.resources(LAB, "sv", ["ram_sdp"], "ram_sdp", {"ADDR_WIDTH": aw, "WIDTH": w})
        rows.append((f"{2 ** aw} x {w}, by hand {bram_count.bram(2 ** aw, w)[0]:g}", r))
    f7lab.show(rows)
    print()
    rows = []
    for top, aw in (("ram_two_reads", 10), ("ram_async_read", 10), ("ram_cleared", 6)):
        r = f7lab.resources(LAB, "sv", ["ram_variants"], top, {"ADDR_WIDTH": aw, "WIDTH": 32})
        rows.append((f"{top}, {2 ** aw} x 32", r))
    f7lab.show(rows)
