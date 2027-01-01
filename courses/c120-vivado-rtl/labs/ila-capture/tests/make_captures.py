# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Simulate the module 3 worker with its ILA stand-in and write captures/*.csv."""
import os
import sys
from pathlib import Path

import c120lab

LAB = Path(__file__).resolve().parent.parent


def make(folder: Path) -> None:
    os.environ["CAPTURES"] = str(folder)
    shared = LAB.parent / "bram-share"
    ext = c120lab.SUFFIX[c120lab.hdl()]
    given = {n: p for n, p in (("shared_ram", shared / "rtl"), ("conj_worker", shared / "solution"))}
    plain = c120lab.source
    c120lab.source = lambda lab, name: given[name] / (name + ext) if name in given else plain(lab, name)
    try:
        c120lab.run(LAB, ["shared_ram", "conj_worker", "ila_worker", "bram_share"], "bram_share", "cocotb_capture")
    finally:
        c120lab.source = plain


if __name__ == "__main__":
    make(LAB / "captures")
    sys.exit(0)
