# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Name the first thing that is wrong, from the bottom up."""


def diagnose(e: dict) -> str:
    """One of: link, no-clock, wrong-clock, power, tile-clock, calibration, stream-reset, no-sync,
    overflow, lost-floor, healthy. Ask about what everything else depends on first."""
    if e["board_id"] != 166:
        return "link"                                   # no other number means anything
    if e["clock_mhz"] == 0:
        return "no-clock"
    off = e["clock_mhz"] / e["clock_expected"] - 1
    if not -0.002 <= off <= 0.015:                      # the library reads a little high, never low
        return "wrong-clock"
    for tile in e["rfdc"].values():
        if not tile.get("Enabled"):
            continue
        state = tile["State"]
        if state < 15:
            return ("power" if state <= 5 else "tile-clock" if state <= 10 else
                    "calibration" if state <= 13 else "stream-reset")
    before, after = e["acc_cnt"]
    if after == before:
        return "no-sync"
    if e["fft_overflow"]:
        return "overflow"
    if e["steps_per_spectrum"] < 1:
        return "lost-floor"
    return "healthy"
