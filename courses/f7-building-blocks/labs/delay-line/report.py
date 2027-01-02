# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""make report: one delay built three ways, and a small RAM at two depths, counted by Yosys."""
import os
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB.parent))

import f7lab  # noqa: E402

if __name__ == "__main__":
    os.environ.setdefault("F7_SRC", "solution")
    rows = []
    for delay in (20, 100):
        p = {"WIDTH": 32, "DELAY": delay}
        rows.append((f"32 x {delay} delay, data reset", f7lab.resources(LAB, "sv", ["delay_line_reset"], "delay_line_reset", p)))
        rows.append((f"32 x {delay} delay, no data reset", f7lab.resources(LAB, "sv", ["delay_line"], "delay_line", p)))
    for aw in (5, 6, 8):
        p = {"WIDTH": 32, "ADDR_WIDTH": aw}
        rows.append((f"{2 ** aw} x 32 RAM, async read", f7lab.resources(LAB, "sv", ["small_ram"], "small_ram", p)))
    f7lab.show(rows)
