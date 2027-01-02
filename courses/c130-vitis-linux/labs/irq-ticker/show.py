#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Run the board's program against the timer model, with the handler that works and with the one that does not.

    python3 show.py            both
    python3 show.py app        your ticker.c
"""
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB.parent / "standalone"))
import c130lab  # noqa: E402


def host(src: str) -> Path:
    return c130lab.build(LAB, f"ticker_{src}", [f"{src}/ticker.c", "host/ticker_host.c", "host/ttc_model.c"], ("ttcps", "xiltimer"))


def board(src: str) -> Path:
    return c130lab.build(LAB, f"main_{src}", [f"{src}/ticker.c", "app/main.c", "host/ttc_model.c"], ("ttcps", "xiltimer"))


if __name__ == "__main__":
    for src in sys.argv[1:] or ["solution", "app"]:
        r = c130lab.run(board(src))
        print(f"$ {src}/ticker.c\n{r.stdout}{r.stderr}")
