#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Check an RFSoC clock plan and the SNR limit its jitter sets, as in 101 module 5.

    python3 clock_plan.py                the RFSoC 4x2 base overlay's plan, checked
    python3 clock_plan.py --jitter 100 --fin 2000    SNR limit for 100 fs at 2 GHz

The 4x2 plan comes from the TICS Pro files PYNQ programs into the LMK04828 and LMX2594
(RFSoC-PYNQ, boards/RFSoC4x2/packages/tics). Frequencies in MHz. Pure Python.
"""
from __future__ import annotations

import argparse
import math
from dataclasses import dataclass

# Ranges from the chips' documentation.
LMK04828_VCO0 = (2370.0, 2630.0)      # TI LMK04828 data sheet, VCO0
LMX2594_VCO = (7500.0, 15000.0)       # TI LMX2594 data sheet
TILE_PLL_VCO = (8500.0, 13200.0)      # AMD PG269, RF-ADC tile PLL
TILE_PLL_N = (13, 160)                # the same table; the reference divider R is taken as 1


@dataclass
class Plan:
    ref_in: float = 10.0          # from the board's Si5395 into the LMK04828
    vcxo: float = 160.0           # the LMK04828's PLL1 VCXO
    lmk_pd: float = 6.4           # LMK04828 PLL2 phase detector
    lmk_vco: float = 2457.6       # LMK04828 PLL2 VCO (VCO0)
    lmk_out: float = 245.76       # to the LMX2594s
    sysref: float = 7.68          # to the converter tiles and the PL
    pl_ref: float = 122.88        # to the PL
    lmx_pd: float = 24.576        # LMX2594 phase detector
    lmx_vco: float = 7864.32
    tile_ref: float = 491.52      # LMX2594 outputs, into each tile's PLL
    fs: float = 4915.2            # converter sample rate
    fabric: float = 307.2         # RF-DC fabric clock in the base overlay


def ratio(a: float, b: float) -> float:
    return a / b


def is_integer(x: float, tol: float = 1e-9) -> bool:
    return abs(x - round(x)) < tol * max(1.0, abs(x))


def check(p: Plan) -> list[str]:
    """Every rule the plan must keep. Returns the problems; an empty list is a good plan."""
    problems = []

    def need_int(name: str, a: float, b: float) -> None:
        if not is_integer(ratio(a, b)):
            problems.append(f"{name}: {a} / {b} = {ratio(a, b):.6g} is not a whole number")

    def need_range(name: str, f: float, lo_hi: tuple[float, float]) -> None:
        lo, hi = lo_hi
        if not lo <= f <= hi:
            problems.append(f"{name}: {f} MHz is outside {lo} to {hi} MHz")

    # Each divider in the chain must be a whole number.
    need_int("LMK PLL1 reference divider", p.ref_in, 0.08)
    need_int("LMK PLL2 reference divider", p.vcxo, p.lmk_pd)
    need_int("LMK PLL2 feedback", p.lmk_vco, p.lmk_pd)
    need_int("LMK divider to the LMX reference", p.lmk_vco, p.lmk_out)
    need_int("LMK SYSREF divider", p.lmk_vco, p.sysref)
    need_int("LMK divider to the PL reference", p.lmk_vco, p.pl_ref)
    need_int("LMX reference divider", p.lmk_out, p.lmx_pd)
    need_int("LMX feedback", p.lmx_vco, p.lmx_pd)
    need_int("LMX output divider", p.lmx_vco, p.tile_ref)
    need_range("LMK04828 VCO", p.lmk_vco, LMK04828_VCO0)
    need_range("LMX2594 VCO", p.lmx_vco, LMX2594_VCO)
    # The tile PLL: VCO = fs * M with M = 2, 3, 4, then even numbers.
    ms = [m for m in [2, 3, 4] + list(range(6, 65, 2)) if TILE_PLL_VCO[0] <= p.fs * m <= TILE_PLL_VCO[1]]
    if not ms:
        problems.append(f"tile PLL: no output divider puts {p.fs} MHz times M inside {TILE_PLL_VCO}")
    elif not any(is_integer(p.fs * m / p.tile_ref) and TILE_PLL_N[0] <= p.fs * m / p.tile_ref <= TILE_PLL_N[1]
                 for m in ms):
        problems.append(f"tile PLL: no whole feedback divider from {TILE_PLL_N[0]} to {TILE_PLL_N[1]} "
                        f"gives {p.fs} MHz from {p.tile_ref} MHz")
    # Multi-tile sync needs SYSREF to divide every clock it aligns.
    for name, f in [("tile reference", p.tile_ref), ("sample clock", p.fs), ("fabric clock", p.fabric),
                    ("PL reference", p.pl_ref)]:
        need_int(f"SYSREF into the {name}", f, p.sysref)
    return problems


def jitter_snr_db(jitter_fs: float, fin_mhz: float) -> float:
    """Best SNR a sampling clock with this RMS jitter allows at this input frequency:
    SNR = -20 log10(2 pi f t_j)."""
    return -20 * math.log10(2 * math.pi * fin_mhz * 1e6 * jitter_fs * 1e-15)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--jitter", type=float, help="RMS clock jitter, fs")
    ap.add_argument("--fin", type=float, default=2000.0, help="input frequency, MHz (default 2000)")
    args = ap.parse_args(argv)
    if args.jitter is not None:
        print(f"{args.jitter} fs RMS jitter at {args.fin} MHz limits SNR to "
              f"{jitter_snr_db(args.jitter, args.fin):.1f} dB")
        return 0
    p = Plan()
    problems = check(p)
    print(f"10 MHz -> LMK04828 (VCO {p.lmk_vco}) -> {p.lmk_out} MHz -> LMX2594 (VCO {p.lmx_vco}) -> "
          f"{p.tile_ref} MHz -> tile PLL -> {p.fs} MSPS;  SYSREF {p.sysref} MHz,  PL {p.pl_ref} MHz")
    for msg in problems:
        print("problem:", msg)
    print("plan OK" if not problems else "plan FAILS")
    return 0 if not problems else 1


if __name__ == "__main__":
    raise SystemExit(main())
