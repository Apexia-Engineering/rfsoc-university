# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""One answer to the health exercise. The order of the questions is the point."""

BOARD_ID = 166            # RFSoC 4x2, 0xA6

VERDICTS = {
    "ok": "link, byte order and clock are all as built",
    "no-link": "nothing read here can be trusted",
    "byte-swapped": "the right numbers with their bytes in the wrong order",
    "no-clock": "the registers work but the fabric clock is not running",
    "wrong-clock": "the fabric runs, at the wrong frequency",
    "slow-link": "the clock is fine, the estimate is stretched by a slow network",
}


def swap(word: int) -> int:
    return int.from_bytes(word.to_bytes(4, "big"), "little")


def classify(board_id: int, rev_rcs: int, scratch_ok: bool, clock_mhz: float, want_mhz: float) -> str:
    # 1. Two constants wired into the design. They are wrong only if the link or the order is.
    if (board_id, rev_rcs) == (swap(BOARD_ID), swap(1)):
        return "byte-swapped"                     # the scratchpad passes here: both trips swap
    if (board_id, rev_rcs) != (BOARD_ID, 1) or not scratch_ok:
        return "no-link"
    # 2. Only now does the counter mean anything.
    if clock_mhz == 0:
        return "no-clock"
    error = clock_mhz / want_mhz - 1
    if error < -0.001:
        return "wrong-clock"                      # delay only adds time, so low is never the network
    if error <= 0.005:
        return "ok"
    return "slow-link" if error < 0.05 else "wrong-clock"
