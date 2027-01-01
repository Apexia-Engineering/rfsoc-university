# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""make report: what the two FIFOs cost at 32 x 32, counted by Yosys."""
import os
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB.parent))

import f7lab  # noqa: E402

if __name__ == "__main__":
    os.environ.setdefault("F7_SRC", "solution")
    p = {"WIDTH": 32, "ADDR_WIDTH": 5}
    f7lab.show([(f"{t}, 32 words x 32 bits", f7lab.resources(LAB, "sv", [t], t, p)) for t in ("fifo_sync", "fifo_async")])
