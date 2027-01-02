#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Does a struct cost anything? Synthesize the reference design with and without them."""
from __future__ import annotations

import os
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB.parent))
import f1map  # noqa: E402

os.chdir(LAB)
for name, files, top in (
    ("package and structs", ["rtl/capture_pkg.sv", "solution/burst_stats.sv"], "burst_stats"),
    ("separate signals", ["flat/burst_stats_flat.sv"], "burst_stats_flat"),
):
    c = f1map.cells([LAB / f for f in files], top)
    if c is None:
        sys.exit("compare: Yosys is not installed. In the course's virtual environment: pip install yowasp-yosys")
    print(f"{name:<22} {f1map.flops(c)} flip-flops, {f1map.logic_luts(c)} LUTs, {c['CARRY4'] + 2 * c['CARRY8']} carry blocks")
