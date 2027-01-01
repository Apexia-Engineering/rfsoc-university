#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The integers AMD's rfdc driver writes for an NCO phase, an NCO frequency and a QMC gain.

The arithmetic follows XRFdc_SetMixerSettings and XRFdc_SetQMCSettings in AMD's embeddedsw
repository: a C cast, so it cuts toward zero and does not round.

    python3 nco_words.py 41.0             phase in degrees
"""
from __future__ import annotations

import sys

PHASE_STEP = 180.0 / 2**17           # degrees per step of the 18-bit phase offset
QMC_GAIN_STEP = 2.0 / 2**14          # per step of the 14-bit gain


def phase_word(deg: float) -> int:
    """18-bit signed phase offset for -180 to 180 degrees."""
    return int(deg * 2**17 / 180.0)


def phase_of(word: int) -> float:
    return word * PHASE_STEP


def freq_word(f_mhz: float, fs_msps: float) -> int:
    """48-bit signed NCO frequency for -fs/2 to fs/2."""
    return int(f_mhz * 2**48 / fs_msps)


def gain_word(gain: float) -> int:
    """14-bit QMC gain word for 0 to just under 2."""
    return int(gain * 2**14 / 2.0)


def slip_deg(f_mhz: float, interval_us: float) -> float:
    """Phase, -180 to 180 degrees, between two NCOs at f_mhz that were reset `interval_us` apart."""
    return (360.0 * f_mhz * interval_us + 180.0) % 360.0 - 180.0


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    deg = float(sys.argv[1])
    w = phase_word(deg)
    print(f"{deg} deg -> word {w} (0x{w & 0x3FFFF:05x}) -> {phase_of(w):.5f} deg, step {PHASE_STEP:.6f} deg")


if __name__ == "__main__":
    main()
