#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""S7 modules 1 and 2: which connector, which balun and what level on the XM655.

    python3 xm655.py --channel ADC 226 2 --board zcu208     where a channel comes out
    python3 xm655.py --freq 1000                            which balun circuits suit a frequency
    python3 xm655.py --freq 1000 --budget --gain 0.5        the level to expect at the ADC

The connector map and the balun figures come from AMD UG1390 and UG1410 (the appendix on the
XM650 and XM655). The converter levels come from AMD DS926. Needs only Python 3.
"""
from __future__ import annotations

import argparse
import math
import sys
from dataclasses import dataclass


@dataclass(frozen=True)
class Circuit:
    """One kind of balun circuit. The card has two for the DACs and two for the ADCs of each."""
    name: str
    label_mhz: tuple[float, float]     # what the silkscreen says
    part: str
    spec_mhz: tuple[float, float]      # what the balun's data sheet says
    loss_db: tuple[float, float]       # insertion loss, typical mid-band and worst case
    balance_db: tuple[float, float]    # amplitude balance, typical and worst case (or typical)


CIRCUITS = [
    # The TCM2-33WX+ is specified as up to 3.0 dB more than its mid-band loss of 0.8 dB.
    Circuit("low", (10, 1000), "TCM2-33WX+", (10, 3000), (0.8, 3.8), (0.7, 0.7)),
    Circuit("mid", (1000, 4000), "BD1631J50100AHF", (1600, 3100), (0.7, 1.0), (0.7, 1.0)),
    Circuit("high", (4000, 5000), "BD3150N50100AHF", (3100, 5000), (0.7, 0.9), (0.8, 1.5)),
    Circuit("top", (5000, 6000), "BD4859N50100AHF", (4800, 5900), (0.6, 0.8), (0.9, 1.5)),
]

BOARD_CHANNELS = {"zcu208": (0, 2), "zcu216": (0, 1, 2, 3)}    # channels each tile brings out
TILES = {"DAC": (228, 229, 230, 231), "ADC": (224, 225, 226, 227)}

ADC_FULL_SCALE_DBM = 1.0                   # DS926, ZU4xDR, attenuator at 0 dB
DAC_MAX_DBM, DAC_MAX_MA = 6.5, 40.5        # DS926, ZU4xDR, below 200 MHz
COMPLEX_DB = 20 * math.log10(0.5)          # PG269, real to I/Q: cos x cos keeps half the amplitude


def jhc(kind: str, tile: int, channel: int, board: str) -> tuple[str, int]:
    """Connector and pair number (1 to 4, from the silkscreen triangle) of a channel."""
    kind = kind.upper()
    if tile not in TILES[kind]:
        raise ValueError(f"there is no {kind} tile {tile}: use {TILES[kind][0]} to {TILES[kind][-1]}")
    if channel not in BOARD_CHANNELS[board]:
        raise ValueError(f"the {board.upper()} brings out channels {BOARD_CHANNELS[board]} of each tile, "
                         f"not channel {channel}: that pad on the XM655 is not connected to a converter")
    t = tile - TILES[kind][0]
    number = (1 if kind == "DAC" else 5) + 2 * (t // 2) + channel % 2
    return f"JHC{number}", 2 * (t % 2) + channel // 2 + 1


def suits(f_mhz: float) -> list[tuple[Circuit, bool, bool]]:
    """Every circuit that the label or the data sheet offers for f: (circuit, by label, by data sheet)."""
    out = []
    for c in CIRCUITS:
        by_label = c.label_mhz[0] <= f_mhz <= c.label_mhz[1]
        by_spec = c.spec_mhz[0] <= f_mhz <= c.spec_mhz[1]
        if by_label or by_spec:
            out.append((c, by_label, by_spec))
    return out


def dac_full_scale_dbm(current_ma: float = 20.0) -> float:
    """Full-scale tone power into 100 ohms, scaled from the data sheet's 6.5 dBm at 40.5 mA."""
    return DAC_MAX_DBM + 20 * math.log10(current_ma / DAC_MAX_MA)


def sinc_db(f_mhz: float, fs_msps: float) -> float:
    """The droop of a DAC that holds each sample for one clock (NRZ mode)."""
    x = f_mhz / fs_msps
    return 20 * math.log10(math.sin(math.pi * x) / (math.pi * x))


def budget(f_mhz: float, amplitude: float, fs_msps: float = 4915.2, current_ma: float = 20.0,
           circuits: tuple[str, ...] = (), cable_db: float = 0.5) -> tuple[float, float, list[tuple[str, float, float]]]:
    """Level at the ADC in dBFS of a real tone: (best, worst, the steps).

    amplitude is the tone's peak as a fraction of the DAC's full scale. A capture of complex
    samples, such as PYNQ's base overlay gives, reads COMPLEX_DB lower than this.
    """
    by_name = {c.name: c for c in CIRCUITS}
    steps = [(f"DAC full scale at {current_ma:g} mA (dBm)", *[dac_full_scale_dbm(current_ma)] * 2),
             ("tone amplitude", *[20 * math.log10(amplitude)] * 2),
             ("DAC sinc droop", *[sinc_db(f_mhz, fs_msps)] * 2)]
    for name in circuits:
        c = by_name[name]
        steps.append((f"balun {c.part}", -c.loss_db[0], -c.loss_db[1]))
    steps.append(("cables", -cable_db, -cable_db))
    steps.append(("dBm to dBFS", -ADC_FULL_SCALE_DBM, -ADC_FULL_SCALE_DBM))
    return sum(s[1] for s in steps), sum(s[2] for s in steps), steps


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--board", choices=sorted(BOARD_CHANNELS), default="zcu208")
    ap.add_argument("--channel", nargs=3, metavar=("KIND", "TILE", "CH"), help="for example ADC 226 2")
    ap.add_argument("--freq", type=float, help="frequency in MHz")
    ap.add_argument("--budget", action="store_true", help="work out the loopback level at --freq")
    ap.add_argument("--gain", type=float, default=0.5, help="base overlay amplitude controller gain (default 0.5)")
    ap.add_argument("--path", nargs="*", default=[], choices=[c.name for c in CIRCUITS],
                    help="balun circuits in the path, such as: low low (default none: a direct loopback)")
    ap.add_argument("--cable", type=float, default=0.5, help="total cable loss in dB (default 0.5; measure yours)")
    a = ap.parse_args(argv)
    if not a.channel and a.freq is None:
        ap.error("give --channel or --freq")
    if a.channel:
        kind, tile, ch = a.channel[0].upper(), int(a.channel[1]), int(a.channel[2])
        try:
            pad, pair = jhc(kind, tile, ch, a.board)
        except (ValueError, KeyError) as err:
            print(f"error: {err}")
            return 1
        print(f"{a.board.upper()} {kind} tile {tile} channel {ch}: pad {pad}, pair {pair} (P and N, two SMA leads)")
    if a.freq is not None and not a.budget:
        print(f"{a.freq:g} MHz")
        for c, label, spec in suits(a.freq):
            print(f"  {c.name:4s} label {c.label_mhz[0]:g}-{c.label_mhz[1]:g}  {c.part:16s} specified {c.spec_mhz[0]:g}-{c.spec_mhz[1]:g} MHz"
                  f"  label {'yes' if label else 'no ':3s} data sheet {'yes' if spec else 'NO'}")
    if a.freq is not None and a.budget:
        best, worst, steps = budget(a.freq, math.sqrt(2) * a.gain, circuits=tuple(a.path), cable_db=a.cable)
        print(f"loopback at {a.freq:g} MHz, gain {a.gain:g}, path {' + '.join(a.path) or 'direct'}")
        for name, b, w in steps:
            print(f"  {name:34s} {b:+6.2f}" + (f"  to {w:+6.2f}" if abs(b - w) > 1e-9 else ""))
        for name, extra in (("at the ADC (dBFS)", 0.0), ("in a complex capture (dBFS)", COMPLEX_DB)):
            print(f"  {name:34s} {best + extra:+6.2f}" + (f"  to {worst + extra:+6.2f}" if abs(best - worst) > 1e-9 else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
