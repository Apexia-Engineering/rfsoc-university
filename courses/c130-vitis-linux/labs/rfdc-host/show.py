#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Print what the driver says in each situation of module 6.

    python3 show.py                     all of them
    python3 show.py tune dac 1234.567   one call, as rf_host.c describes
"""
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB.parent / "standalone"))
import c130lab  # noqa: E402

CASES = ["status", "status no-clock", "status reset", "status off", "naive dac 1300 off", "naive adc 1300",
         "tune adc 1300", "tune dac 1300", "tune dac 3500", "tune adc 3500", "late-zone 3500",
         "tune dac 1234.567", "float 1234.567"]


def program(src: str = "solution") -> Path:
    return c130lab.build(LAB, f"rf_host_{src}", [f"{src}/rf.c", "host/rf_host.c", "host/rfdc_model.c", "host/rf_design.c"], ("rfdc",))


if __name__ == "__main__":
    exe = program()
    for case in [" ".join(sys.argv[1:])] if sys.argv[1:] else CASES:
        print(f"$ rf_host {case}")
        print(c130lab.run(exe, *case.split()).stdout.strip("\r\n"), "\n")
