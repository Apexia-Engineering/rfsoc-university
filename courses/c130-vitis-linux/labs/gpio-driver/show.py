#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Print what module 3's driver layer does, and run the board's program against the model.

    python3 show.py             with the reference answer
    python3 show.py app         with yours
"""
import os
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB.parent / "standalone"))
import c130lab  # noqa: E402

CALLS = ["open 0xA0000000", "open 0xA0010000", "open 0xA0020000", "open 1", "open 0", "show 0xE 255", "show 0x1E 256",
         "elapsed 16777000 200", "careless 0xA0020000"]


def host(src: str) -> Path:
    return c130lab.build(LAB, f"gpio_{src}", [f"{src}/leds.c", "host/gpio_host.c", "host/gpio_model.c"], ("gpio", "xiltimer"))


def board(src: str) -> Path:
    return c130lab.build(LAB, f"main_{src}", [f"{src}/leds.c", "app/main.c", "host/gpio_model.c"], ("gpio", "xiltimer"))


def both(r) -> str:
    return (r.stdout + r.stderr).strip().replace(str(c130lab.get_drivers.folder()) + "/", "")


if __name__ == "__main__":
    src = sys.argv[1] if len(sys.argv) > 1 else "solution"
    for call in CALLS:
        print(f"$ {call}\n{both(c130lab.run(host(src), *call.split()))}\n")
    print("$ the board's program")
    print(both(c130lab.run(board(src))))
    for name, what in (("C130_NO_PL", "nobody has loaded the bitstream"), ("C130_NO_CLOCK", "the GPIO has no clock")):
        os.environ[name] = "1"
        print(f"\n$ the board's program, and {what}")
        print(both(c130lab.run(board(src))))
        del os.environ[name]
