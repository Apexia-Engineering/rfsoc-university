# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""make report: what lands inside a DSP48E2, counted by Yosys."""
import os
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB.parent))

import f7lab  # noqa: E402

if __name__ == "__main__":
    os.environ.setdefault("F7_SRC", "solution")
    count = lambda *args, **kw: f7lab.resources(LAB, "sv", *args, **kw)
    rows = [("UltraScale+, multiplier alone", {"cells": {}} | dict.fromkeys(("lut", "lutram", "srl", "ff", "carry8", "bram", "uram", "dsp"), ""))]
    for a, b in ((27, 18), (28, 18), (27, 19), (32, 32)):
        rows.append((f"  {a} x {b} signed", count(["mults"], "mult_reg", {"A_W": a, "B_W": b})))
    rows.append(("7 series, registers packed too", dict.fromkeys(("lut", "lutram", "srl", "ff", "carry8", "bram", "uram", "dsp"), "")))
    rows.append(("  mac, 25 x 18 + 48", count(["mac"], "mac", {"A_W": 25}, family="xc7")))
    rows.append(("  25 x 18, no reset", count(["mults"], "mult_reg", {"A_W": 25}, family="xc7")))
    rows.append(("  25 x 18, asynchronous reset", count(["mults"], "mult_async", {"A_W": 25}, family="xc7")))
    f7lab.show(rows)
