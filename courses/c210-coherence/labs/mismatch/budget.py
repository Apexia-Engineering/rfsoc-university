#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""What each part can do to the phase between two channels at one frequency.

    python3 budget.py --freq 3500 [--fs 4915.2] [--mm 2] [--length 1000]
"""
from __future__ import annotations

import argparse

import parts


def degrees(f_mhz: float, ps: float) -> float:
    """Size of the phase that a delay makes, in degrees."""
    return 360.0 * f_mhz * abs(ps) * 1e-6


def rows(f_mhz: float, fs_msps: float, mm: float, length_mm: float) -> list[tuple[str, float | None, float]]:
    """(what, picoseconds or None, degrees) for every line of the table."""
    sf, form, ll = (parts.CABLES[k] for k in ("sucoflex-104", "sucoform-86", "ll142"))
    out: list[tuple[str, float | None, float]] = []

    def delay(what: str, ps: float) -> None:
        out.append((what, abs(ps), degrees(f_mhz, ps)))

    delay(f"{mm:g} mm of cable, SUCOFLEX 104", mm * sf["ps_per_mm"])
    delay("MTS, general: 1 sample", 1e6 / fs_msps * parts.MTS_SAMPLES)
    delay("MTS with a forwarded clock: 10 ps", parts.MTS_FORWARDED_PS)
    whole = length_mm * ll["ps_per_mm"]
    delay(f"{length_mm / 1000:g} m of LL142, 10 to 22 deg C", whole * ll["ppm_10_to_22"] * 1e-6)
    delay(f"{length_mm / 1000:g} m of LL142, 22 to 80 deg C", whole * ll["ppm_22_to_80"] * 1e-6)
    out.append(("bending a SUCOFORM 86 cable", None, form["bend_deg_per_ghz"] * f_mhz / 1000))
    try:
        s = parts.splitter(f_mhz)
        out.append(("8-way splitter, port to port, typical", None, s["phase_typ"]))
        out.append(("8-way splitter, port to port, maximum", None, s["phase_max"]))
    except ValueError:
        pass
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--freq", type=float, default=3500.0, help="RF frequency in MHz")
    ap.add_argument("--fs", type=float, default=4915.2, help="converter rate in MSPS")
    ap.add_argument("--mm", type=float, default=2.0, help="cable length difference in mm")
    ap.add_argument("--length", type=float, default=1000.0, help="cable length in mm, for temperature")
    a = ap.parse_args()
    print(f"at {a.freq:g} MHz, 1 ps is {degrees(a.freq, 1):.2f} degrees")
    for what, ps, deg in rows(a.freq, a.fs, a.mm, a.length):
        print(f"  {what:42s}{'' if ps is None else f'{ps:8.2f} ps':>11s}{deg:9.2f} deg")


if __name__ == "__main__":
    main()
