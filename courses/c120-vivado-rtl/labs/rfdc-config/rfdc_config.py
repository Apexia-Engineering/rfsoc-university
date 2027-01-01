#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Settings for one converter of a Gen 3 RFSoC: stream clock, legal word counts, tile PLL.

    python3 rfdc_config.py adc 4915.2 16                 every word count for decimation by 16
    python3 rfdc_config.py adc 4915.2 2 --words 8        check one choice
    python3 rfdc_config.py dac 4915.2 16 --words 2
    python3 rfdc_config.py adc 4915.2 16 --words 1 --tcl 0 0    the IP's parameters for tile 0, converter 0
    python3 rfdc_config.py adc 4915.2 1 --mode real

The rule (AMD PG269): words per second on a stream = sample rate x k / rate change, and
stream clock = words per second / words per beat. A word is 16 bits. k is 2 only where one stream
carries I and Q together: every DAC stream with I/Q input, and the ADC streams of a quad tile.
A dual ADC tile, which is what the XCZU48DR has, uses two streams instead, so k is 1.
"""
from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass

RATE_CHANGE = (1, 2, 3, 4, 5, 6, 8, 10, 12, 16, 20, 24, 40)      # PG269, Gen 3
MAX_WORDS = {"adc": 12, "dac": 16}                                # PG269: 192 and 256 bits
MAX_CLOCK = 614.0                      # DS926, ZU48DR. 625 for a DAC that bypasses the mixer and filters
MAX_FS = {"adc": 5000.0, "adc-quad": 2500.0, "dac": 10000.0}      # DS926, clocking table for ZU4xDR
OUTCLK_DIV = (8, 16, 32, 64, 128)      # clk_adcX and clk_dacX: sample rate divided by these
REF = (102.40625, 615.0)                                          # DS926, tile PLL reference after R
VCO = {"adc": (8500.0, 13200.0), "dac": (7863.0, 13760.0)}        # PG269
M_ADC = (2, 3, 4, *range(6, 65, 2))
DAC_HOLE = (6882.0, 7863.0)            # DS926: the DAC tile's PLL has no output between these


@dataclass(frozen=True)
class Config:
    kind: str                  # "adc" or "dac"
    fs: float                  # MSPS
    factor: int                # decimation or interpolation
    words: int = 1             # "Samples per AXI4-Stream Word": 16-bit words in one beat of one stream
    mode: str = "iq"           # "iq" or "real", on the digital side
    quad: bool = False         # quad ADC tile (XCZU49DR), not the dual tile of the XCZU48DR
    ref: float = 491.52        # MHz into the tile's PLL

    @property
    def interleaved(self) -> bool:
        """Do I and Q share one stream?"""
        return self.mode == "iq" and (self.kind == "dac" or self.quad)

    @property
    def streams(self) -> int:
        return 2 if self.mode == "iq" and not self.interleaved else 1

    @property
    def mwords(self) -> float:
        """Million words a second on each stream."""
        return self.fs * (2 if self.interleaved else 1) / self.factor

    @property
    def clock(self) -> float:
        """The frequency the AXI4-Stream clock input must have, MHz."""
        return self.mwords / self.words

    @property
    def samples_per_clock(self) -> float:
        """Complex (or real) samples in one clock."""
        return self.words / 2 if self.interleaved else self.words

    @property
    def rate(self) -> float:
        """Sample rate on the digital side, MSPS."""
        return self.fs / self.factor

    @property
    def usable(self) -> float:
        """Bandwidth you can use, MHz: 80 % of what the slow side can carry, or one Nyquist zone."""
        if self.factor == 1:
            return self.fs / 2
        return self.rate * (0.8 if self.mode == "iq" else 0.4)

    @property
    def clock_limit(self) -> float:
        return 625.0 if self.kind == "dac" and self.mode == "real" and self.factor == 1 else MAX_CLOCK


def outclk_divider(c: Config) -> int | None:
    """The tile's own output clock that equals the stream clock, as a divider of fs, or None."""
    return next((d for d in OUTCLK_DIV if abs(c.fs / d - c.clock) < 1e-6), None)


def problems(c: Config) -> list[str]:
    out = []
    fs_max = MAX_FS["adc-quad" if c.quad else c.kind]
    if c.factor not in RATE_CHANGE:
        out.append(f"a rate change of {c.factor} does not exist; choose from {', '.join(map(str, RATE_CHANGE))}")
    if c.fs > fs_max:
        out.append(f"{c.fs:g} MSPS is above the {fs_max:g} MSPS of this converter")
    if not 1 <= c.words <= MAX_WORDS[c.kind]:
        out.append(f"{c.words} words do not fit: 1 to {MAX_WORDS[c.kind]} are possible")
    if c.interleaved and c.words % 2:
        out.append("I and Q share this stream, so the number of words must be even")
    if c.clock > c.clock_limit:
        out.append(f"the stream clock would be {c.clock:g} MHz, above the {c.clock_limit:g} MHz limit of the interface")
    return out


def legal(c: Config) -> list[Config]:
    """Every word count that keeps the rules, for the same converter settings."""
    every = (Config(c.kind, c.fs, c.factor, w, c.mode, c.quad, c.ref) for w in range(1, MAX_WORDS[c.kind] + 1))
    return [x for x in every if not problems(x)]


def tile_pll(kind: str, fs: float, ref: float) -> list[tuple[int, int, int, float]]:
    """(R, N, M, VCO in MHz) for every setting of the tile PLL that gives fs from ref."""
    if kind == "dac" and DAC_HOLE[0] < fs < DAC_HOLE[1]:
        return []
    out, (lo, hi) = [], VCO[kind]
    for m in (M_ADC if kind == "adc" else (1, *M_ADC)):
        if not lo <= fs * m <= hi:
            continue
        for r in range(1, 5):
            n = fs * m / (ref / r)
            if REF[0] <= ref / r <= REF[1] and 13 <= round(n) <= 160 and abs(n - round(n)) < 1e-9 * n:
                out.append((r, round(n), m, fs * m))
    return out


def tcl(c: Config, tile: int, block: int, nco_ghz: float = -1.2288) -> str:
    """The IP parameters for one converter. block is 0 or 2 on a dual tile."""
    t, tb, out = f"{c.kind.upper()}{tile}", f"{tile}{block}", []
    k = c.kind.upper()
    div = outclk_divider(c)
    out += [(f"{t}_Sampling_Rate", f"{c.fs / 1000:g}"), (f"{t}_PLL_Enable", "true"), (f"{t}_Refclk_Freq", f"{c.ref:.3f}")]
    if div:
        out.append((f"{t}_Outclk_Freq", f"{c.clock:.3f}"))
    out += [(f"{k}_Slice{tb}_Enable", "true"), (f"{k}_Data_Width{tb}", str(c.words))]
    if k == "ADC":
        out += [(f"ADC_Data_Type{tb}", "1" if c.mode == "iq" else "0"), (f"ADC_Decimation_Mode{tb}", str(c.factor))]
    else:
        out.append((f"DAC_Interpolation_Mode{tb}", str(c.factor)))
    if c.mode == "iq":
        out += [(f"{k}_Mixer_Type{tb}", "2"), (f"{k}_Mixer_Mode{tb}", "0"),
                (f"{k}_NCO_Freq{tb}", f"{nco_ghz if k == 'ADC' else -nco_ghz:g}")]
    return "\n".join(f"CONFIG.{n} {{{v}}} \\" for n, v in out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("kind", choices=["adc", "dac"])
    ap.add_argument("fs", type=float, help="sample rate, MSPS")
    ap.add_argument("factor", type=int, help="decimation (ADC) or interpolation (DAC)")
    ap.add_argument("--words", type=int, help="samples per AXI4-Stream word")
    ap.add_argument("--mode", choices=["iq", "real"], default="iq")
    ap.add_argument("--quad", action="store_true", help="a quad ADC tile, as on the ZCU216")
    ap.add_argument("--ref", type=float, default=491.52, help="tile reference clock, MHz")
    ap.add_argument("--tcl", nargs=2, type=int, metavar=("TILE", "BLOCK"), help="print the IP's parameters")
    args = ap.parse_args(argv)
    c = Config(args.kind, args.fs, args.factor, args.words or 2, args.mode, args.quad, args.ref)

    bad = problems(c) if args.words else problems(Config(c.kind, c.fs, c.factor, MAX_WORDS[c.kind], c.mode, c.quad))
    for p in bad:
        print("problem:", p)
    if bad:
        return 1
    if args.words and args.tcl:
        print(tcl(c, *args.tcl))
        return 0
    what = "complex" if c.mode == "iq" else "real"
    print(f"{args.kind.upper()} at {c.fs:g} MSPS, rate change {c.factor}: {c.rate:g} MSPS {what}, "
          f"{c.usable:g} MHz usable")
    print(f"{c.streams} stream{'s' if c.streams > 1 else ''} for each converter, {c.mwords:g} million words a second on each")
    pll = tile_pll(c.kind, c.fs, c.ref)
    if pll:
        r, n, m, vco = pll[0]
        print(f"tile PLL from {c.ref:g} MHz: R {r}, N {n}, M {m}, VCO {vco:g} MHz")
    else:
        print(f"problem: the tile PLL cannot make {c.fs:g} MSPS from {c.ref:g} MHz")
    rows = [c] if args.words else legal(c)
    for x in rows:
        div = outclk_divider(x)
        own = f"the tile can make it: fs/{div}" if div else "needs an MMCM"
        print(f"{x.words:>3} words  {16 * x.words:>3} bits  {x.clock:8.3f} MHz  "
              f"{x.samples_per_clock:g} {what} a clock  {own}")
    return 0 if pll else 1


if __name__ == "__main__":
    sys.exit(main())
