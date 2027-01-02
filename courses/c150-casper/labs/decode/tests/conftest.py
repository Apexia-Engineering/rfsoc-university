# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
import os
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(LAB / os.environ.get("C150_SRC", "solution")), str(LAB), str(LAB.parent / "sim-spec"), str(LAB.parent / "casper-dsp")]
if os.environ.get("C150_SRC") == "starter":                  # mistakes.py puts the solution first: load yours before it does
    import decode  # noqa: F401
