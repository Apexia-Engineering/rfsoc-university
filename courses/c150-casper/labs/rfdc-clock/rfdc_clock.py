#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Will this RFDC yellow block build, and will it do what you think? For the RFSoC 4x2.

    python3 rfdc_clock.py --fs 3932.16 --dec 2 --spc 8 --user 245.76 --iq --center 983.04
    python3 rfdc_clock.py --fs 4915.2 --options          every decimation and width that fits
    python3 rfdc_clock.py --fs 4915.2 --refs             the tile PLL's reference clocks

The rules are CASPER's own, read from mlib_devel: update_axis_clk.m, calc_rfpll_vco.m,
calc_refclk.m, get_rfsoc_properties.m, rfdc.py and clk_factors.py. They are the same on the
branches m2021a and m2022a. Rates in MSPS, clocks in MHz. Needs nothing but Python.
"""
from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass

# ---------------------------------------------------------------- the block's own rules
FS_MIN, FS_MAX = 500.0, 5000.0                  # get_rfsoc_properties.m, xczu48dr
VCO_MIN, VCO_MAX = 8500.0, 13200.0              # calc_rfpll_vco.m, Gen 3
REF_MIN, REF_MAX = 102.406, 1230.0              # calc_refclk.m
DECIMATIONS = (1, 2, 3, 4, 5, 6, 8, 10, 12, 16, 20, 24, 40)
WIDTHS = range(1, 13)                           # samples per clock, update_axis_clk.m, Gen 3
AXIS_MAX = 512.0                                # update_axis_clk.m

# ------------------------------------------------------------------ the RFSoC 4x2 board
TILE_REF, PL_CLK = 491.52, 122.88
RECEIVERS = {                                   # name: (tile, ADC in the tile, adc_chan_sel)
    "ADC_D": (224, 0, 0), "ADC_C": (224, 1, 1), "ADC_B": (226, 0, 2), "ADC_A": (226, 1, 3)}


def ports(name: str, iq: bool) -> list[str]:
    """The block's output ports for one connector. Dual tiles put I and Q on separate ports."""
    tile, adc, _ = RECEIVERS[name]
    first = f"m{tile - 224}{2 * adc}_axis_tdata"
    return [first, f"m{tile - 224}{2 * adc + 1}_axis_tdata"] if iq else [first]


def pll(fs: float) -> tuple[int, float] | None:
    """(output divider M, VCO) the block picks: the first M that puts the VCO in its range."""
    for m in (2, 3, *range(4, 65, 2)):
        if VCO_MIN <= fs * m <= VCO_MAX:
            return m, fs * m
        if fs * m > VCO_MAX:
            return None
    return None


def references(fs: float) -> dict[float, int]:
    """Every reference clock in the block's list, with its feedback divider."""
    got = pll(fs)
    if got is None:
        return {}
    return {round(got[1] / n, 3): n for n in range(13, 256) if REF_MIN <= round(got[1] / n, 3) <= REF_MAX}


def axis_clock(fs: float, dec: int, spc: int) -> float:
    """"Required AXI4-Stream Clock", rounded as the block rounds it."""
    return round(fs / dec / spc, 3)


def widths(fs: float, dec: int) -> list[int]:
    """"Samples per AXI4-Stream Cycle": the choices the block offers."""
    return [w for w in WIDTHS if axis_clock(fs, dec, w) <= AXIS_MAX]


def fabric_clock(pl_clk: float, wanted: float) -> tuple[float, int, int, int]:
    """(what you get, multiply, divide, input divide) from CASPER's search for the clock generator.
    It takes the nearest frequency that it can make, and says nothing when that is not yours."""
    best, pick = 1000.0, (1, 1, 1)
    for mult in range(8, 65, 2):
        for div in range(2, 128):
            for div_in in range(5 if pl_clk >= 315 else 1, 81):
                if 800.0 < pl_clk * mult / div_in < 1600.0:
                    diff = abs(pl_clk * mult / div / div_in - wanted)
                    if diff < best:
                        best, pick = diff, (mult, div, div_in)
    mult, div, div_in = pick
    return pl_clk * mult / div / div_in, mult, div, div_in


# --------------------------------------------------------------------- where things land
def zone(f: float, fs: float) -> int:
    return int(f // (fs / 2)) + 1


def nco_for(center: float, fs: float) -> float:
    """NCO frequency in GHz that puts `center` in the middle of an I/Q output, the right way up.
    Odd zones want a negative number. Even zones want a positive one."""
    return -((center + fs / 2) % fs - fs / 2) / 1000 + 0.0


def lands_at(f: float, fs: float, nco_ghz: float, out_rate: float) -> tuple[float, bool, bool]:
    """(offset from the middle of the I/Q band in MHz, mirrored?, inside the band?) of a real tone
    at f. The mixer sees a real tone twice, at +f and at -f. This is the one nearer the middle."""
    picks = []
    for sign in (1, -1):
        d = (sign * f + nco_ghz * 1000 + fs / 2) % fs - fs / 2
        picks.append((abs(d), round(d, 6) + 0.0, sign < 0))
    size, d, mirrored = min(picks)
    return d, mirrored, size <= out_rate / 2


@dataclass
class Problem:
    who: str                # who tells you, and when
    what: str

    def __str__(self) -> str:
        return f"PROBLEM  {self.what}\n         {self.who}"


def check(fs: float, dec: int, spc: int, user: float, ref: float = TILE_REF, pl_clk: float = PL_CLK,
          iq: bool = False, nco: float | None = None) -> list[Problem]:
    block, python, nobody = ("the block's window refuses it", "CASPER's Python stops the build",
                             "nobody tells you")
    out = []
    if not FS_MIN <= fs <= FS_MAX:
        out.append(Problem(block, f"the sample rate must be {FS_MIN:g} to {FS_MAX:g} MSPS"))
        return out
    refs = references(fs)
    if not refs:
        out.append(Problem(block, f"no PLL setting reaches {fs:g} MSPS"))
    elif ref not in refs:
        out.append(Problem(block, f"{ref:g} MHz is not in the list of reference clocks for {fs:g} MSPS"))
    if ref != TILE_REF:
        out.append(Problem(nobody, f"the board's clock file gives the tiles {TILE_REF} MHz, not {ref:g}"))
    if dec not in DECIMATIONS:
        out.append(Problem(block, f"decimation {dec} is not offered"))
    elif spc not in widths(fs, dec):
        out.append(Problem(block, f"{spc} samples per clock needs {axis_clock(fs, dec, spc):g} MHz, or is "
                                  f"more than 12. Offered: {', '.join(map(str, widths(fs, dec)))}"))
    need = axis_clock(fs, dec, spc)
    if need != user:
        out.append(Problem(python, f"the RFDC needs {need:.3f} MHz, the platform block says {user:.3f}"))
    got = fabric_clock(pl_clk, user)[0]
    if abs(got - user) > 1e-6:
        out.append(Problem(nobody, f"{user:g} MHz cannot be made from {pl_clk:g}: the logic will run at "
                                   f"{got:.3f} MHz"))
    if iq and nco == 0:
        out.append(Problem(nobody, "I/Q output with the NCO at 0: the band is centred on DC"))
    return out


def describe(fs: float, dec: int, spc: int, iq: bool, center: float | None) -> str:
    rate = fs / dec
    bits = 16 * spc * (2 if iq else 1)
    lines = [f"into the logic   {rate:.2f} MSPS {'I/Q' if iq else 'real'}, {spc} per clock at "
             f"{axis_clock(fs, dec, spc):.3f} MHz, {bits} bits per clock and ADC, "
             f"{bits * axis_clock(fs, dec, spc) / 1000:.2f} Gb/s"]
    got = pll(fs)
    if got:
        lines.append(f"tile PLL         VCO {got[1]:.2f} MHz, then / {got[0]}")
    if iq and center is not None:
        nco, z = nco_for(center, fs), zone(center, fs)
        half = 0.8 * rate / 2 if dec > 1 else rate / 2
        lines.append(f"NCO              {nco:+.5f} GHz puts {center:g} MHz in the middle (Nyquist zone {z})")
        lines.append(f"usable band      {center - half:.2f} to {center + half:.2f} MHz")
    elif not iq:
        top = 0.8 * rate / 2 if dec > 1 else rate / 2
        lines.append(f"usable band      0 to {top:.2f} MHz")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--fs", type=float, default=3932.16, help="sample rate, MSPS")
    ap.add_argument("--dec", type=int, default=2, help="decimation")
    ap.add_argument("--spc", type=int, default=8, help="samples per AXI4-Stream cycle")
    ap.add_argument("--user", type=float, help="User IP Clock Rate of the platform block, MHz")
    ap.add_argument("--ref", type=float, default=TILE_REF, help="tile reference clock, MHz")
    ap.add_argument("--pl", type=float, default=PL_CLK, help="RFPLL PL Clock Rate, MHz")
    ap.add_argument("--iq", action="store_true", help="I/Q output with the fine mixer")
    ap.add_argument("--center", type=float, help="with --iq: RF frequency for the middle, MHz")
    ap.add_argument("--options", action="store_true", help="list every setting that fits this rate")
    ap.add_argument("--refs", action="store_true", help="list the reference clocks for this rate")
    args = ap.parse_args(argv)
    if args.refs:
        print("  ".join(f"{r:g}" for r in references(args.fs)))
        return 0
    if args.options:
        for dec in DECIMATIONS:
            print(f"{dec:>3}x  " + "  ".join(f"{w}:{axis_clock(args.fs, dec, w):g}" for w in widths(args.fs, dec)))
        return 0
    user = axis_clock(args.fs, args.dec, args.spc) if args.user is None else args.user
    nco = nco_for(args.center, args.fs) if args.iq and args.center is not None else None
    problems = check(args.fs, args.dec, args.spc, user, args.ref, args.pl, args.iq, nco)
    print(describe(args.fs, args.dec, args.spc, args.iq, args.center))
    got, mult, div, div_in = fabric_clock(args.pl, user)
    print(f"fabric clock     {args.pl:g} x {mult} / {div} / {div_in} = {got:.3f} MHz")
    for p in problems:
        print(p)
    print("fits" if not problems else f"{len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
