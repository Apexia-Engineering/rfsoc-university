# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Name the first thing that is wrong, from the bottom up. Make the tests pass: make test."""


def diagnose(e: dict) -> str:
    """One of: link, no-clock, wrong-clock, power, tile-clock, calibration, stream-reset, no-sync,
    overflow, lost-floor, healthy. Ask about what everything else depends on first."""
    # e["board_id"], e["clock_mhz"], e["clock_expected"], e["acc_cnt"] (two reads, 5 s apart),
    # e["rfdc"]["ADC0"]["State"], e["fft_overflow"], e["steps_per_spectrum"]
    return "healthy"
