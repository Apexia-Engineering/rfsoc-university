#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Where did a converter tile stop in its start-up, and what does it wait for?

    python3 tile_state.py 6
    python3 tile_state.py 15 15 14 6         one number for each tile

The number is the tile's Current State register, offset 0x000C in the tile's registers (PG269).
The driver reports the same number. The steps are those of PG269's power-on sequence.
"""
from __future__ import annotations

import sys

STEPS = [
    (0, 2, "configuration", "the tile's analog supplies", "Check the board's power rails. After a bitstream load this takes up to 25 ms."),
    (3, 5, "power adjustment", "the supplies to settle, and tile 0 of the same kind",
     "If tile 0 is in use it must get at least to state 4. A tile that was shut down also rests at 3."),
    (6, 10, "clocks", "a clock at the tile's input, then the lock of the tile's PLL",
     "Program the clock chips, then restart the tile. If the clock is there, compare its frequency with the IP's setting."),
    (11, 13, "calibration", "the ADC's first calibration (about 63 ms on Gen 3)",
     "Read again. If it stays here, the ADC input is outside its common-mode range."),
    (14, 14, "stream reset", "the AXI4-Stream reset of this tile to be released",
     "Look at mX_axis_aresetn or sX_axis_aresetn, and at the clock of the block that makes it."),
    (15, 15, "done", "nothing", "The tile runs."),
]


def explain(state: int) -> tuple[str, str, str]:
    for lo, hi, name, waits, todo in STEPS:
        if lo <= state <= hi:
            return name, waits, todo
    raise ValueError(f"{state} is not a state: the register reads 0 to 15. Did you read the right address?")


def main() -> int:
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"):
        print(__doc__)
        return 0
    for n, text in enumerate(sys.argv[1:]):
        state = int(text, 0)
        name, waits, todo = explain(state)
        print(f"tile {n}: state {state}, {name}. Waits for {waits}. {todo}" if state < 15 else f"tile {n}: state 15, done.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
