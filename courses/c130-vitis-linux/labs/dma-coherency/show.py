#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Print what each cache mistake of module 4 looks like, on the A53 and on the R5.

    python3 show.py                       all of them
    python3 show.py a53 mistake before    one, as dma_host.c describes
"""
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB.parent / "standalone"))
import c130lab  # noqa: E402

CASES = [f"mistake {k}" for k in ("none", "before", "after", "both")] + [
    "mistake none quiet", "mistake none again", "mistake before again", "mistake after again", "shared 0", "shared 16"]


def program(core: str = "a53", src: str = "solution") -> Path:
    flags = ("-DCORTEX_R5",) if core == "r5" else ()
    return c130lab.build(LAB, f"dma_{core}_{src}", [f"{src}/stream_dma.c", "host/dma_host.c", "host/dma_model.c", "host/memory_model.c"],
                         ("axidma",), flags)


if __name__ == "__main__":
    jobs = [(sys.argv[1], " ".join(sys.argv[2:]))] if len(sys.argv) > 2 else [(c, k) for c in ("a53", "r5") for k in CASES]
    for core, case in jobs:
        print(f"$ {core}: {case}")
        print(c130lab.run(program(core), *case.split()).stdout)
