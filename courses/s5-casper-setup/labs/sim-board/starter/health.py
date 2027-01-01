# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Your turn: turn five readings into a diagnosis. Edit this file, then run `make test`.

classify() gets what anyone can read from a CASPER board in three seconds:

    board_id     sys_board_id, as an unsigned number
    rev_rcs      sys_rev_rcs, as an unsigned number. Every RFSoC 4x2 design has 1 here
    scratch_ok   True if sys_scratchpad gave back every pattern written to it
    clock_mhz    casperfpga's estimate_fpga_clock(): counts in a 2 s sleep, divided by 2 s
    want_mhz     the clock the .fpg header says the design was built for

and returns one of the names in VERDICTS. Decide the order of the questions first: what has to be
true before the clock reading means anything?
"""

BOARD_ID = 166            # RFSoC 4x2, 0xA6

VERDICTS = {
    "ok": "link, byte order and clock are all as built",
    "no-link": "nothing read here can be trusted",
    "byte-swapped": "the right numbers with their bytes in the wrong order",
    "no-clock": "the registers work but the fabric clock is not running",
    "wrong-clock": "the fabric runs, at the wrong frequency",
    "slow-link": "the clock is fine, the estimate is stretched by a slow network",
}


def classify(board_id: int, rev_rcs: int, scratch_ok: bool, clock_mhz: float, want_mhz: float) -> str:
    # A hint on the numbers: a healthy estimate comes out between 0 and about 0.5 % HIGH, never low.
    # A slow network can add up to a few per cent. It cannot take any away.
    return "ok"
