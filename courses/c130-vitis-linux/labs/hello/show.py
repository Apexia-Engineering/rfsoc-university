#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Run app/hello.c on this computer, with AMD's xil_printf and timer library and a model of the counter.

    python3 show.py             with your app/fixed.c
    python3 show.py solution    with the reference answer
    python3 show.py printf      what AMD's xil_printf makes of some formats
"""
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB.parent / "standalone"))
import c130lab  # noqa: E402

if __name__ == "__main__":
    src = sys.argv[1] if len(sys.argv) > 1 else "app"
    if src == "printf":
        exe = c130lab.build(LAB, "check_solution", ["solution/fixed.c", "host/hello_host.c"], ("uartps",))
        sys.exit(print(c130lab.run(exe, "printf").stdout, end=""))
    exe = c130lab.build(LAB, f"hello_{src}", [f"{src}/fixed.c", "app/hello.c", "host/hello_run.c"], ("xiltimer",))
    print(c130lab.run(exe).stdout)
