#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Which layer is broken? Run it on the board, as root, while your program is trying to work.

    python3 pl_doctor.py 0xA0000000 0x10000 "pl_ps_irq0[0]" uio_pdrv_genirq
    python3 pl_doctor.py 0xA0000000 0x10000 "pl_ps_irq0[0]" uio_pdrv_genirq --root saved-board/

It only reads files that Linux keeps anyway. It does not touch the block, so it cannot hang.
"""
from __future__ import annotations

import argparse
import os
import re
import sys
import tempfile
import time
from pathlib import Path

LAB = Path(__file__).resolve().parent
sys.path[:0] = [str(LAB), str(LAB / os.environ.get("SRC", "solution"))]
from board import Board, Want  # noqa: E402
from doctor import diagnose  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("address", type=lambda s: int(s, 0))
    ap.add_argument("size", type=lambda s: int(s, 0))
    ap.add_argument("pin", help='where the interrupt is wired: "pl_ps_irq0[0]" to "pl_ps_irq1[7]"')
    ap.add_argument("driver")
    ap.add_argument("--root", default="/")
    a = ap.parse_args()
    m = re.fullmatch(r"pl_ps_irq([01])\[([0-7])\]", a.pin)
    if not m:
        ap.error("the pin looks like pl_ps_irq0[0]")
    want = Want(a.address, a.size, (89, 104)[int(m[1])] + int(m[2]), a.driver)
    later = None
    if a.root == "/":                               # two looks at /proc/interrupts, one second apart
        before = Path("/proc/interrupts").read_text()
        time.sleep(1)
        later = Board("/")
        with tempfile.TemporaryDirectory() as t:
            first = Path(t)
            (first / "proc").mkdir()
            (first / "proc/interrupts").write_text(before)
            for name in ("sys", "proc/device-tree"):
                (first / name).symlink_to("/" + name)
            layer, text = diagnose(Board(first), want, later)
    else:
        layer, text = diagnose(Board(a.root), want)
    print(f"{layer}: {text}")
    return 0 if layer == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
