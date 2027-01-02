#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Work out the rate at every point of a receive chain, and compare a converter Tcl with it.

    python3 chain_plan.py                                  the capstone: 4915.2 MSPS, by 16, ADC_A
    python3 chain_plan.py --part XCZU49DR                  the same chain on a ZCU216
    python3 chain_plan.py --fs 2457.6 --decim 8 --part XCZU49DR
    python3 chain_plan.py --tcl examples/exported.tcl      does a tool's export match the plan?
    python3 chain_plan.py --fs 625 --decim 1 --then 2 --spc 1 --nco 0 --part none
                                                           rates only, for a chain in any tool

MHz and MSPS throughout. The Tcl reader looks for the RF Data Converter's CONFIG properties, the
names Vivado itself writes, so it reads Vivado's own exports too.
"""
from __future__ import annotations

import argparse
import re
from dataclasses import dataclass
from pathlib import Path

# RF-ADC sample rate limits, MSPS: the ranges SoC Blockset's RF Data Converter block accepts.
ADC_RANGE = {"XCZU28DR": (1000, 4096), "XCZU48DR": (1000, 5000), "XCZU49DR": (500, 2500)}
# Gen 3 decimation factors (PG269).
DECIMATION = (1, 2, 3, 4, 5, 6, 8, 10, 12, 16, 20, 24, 40)
PASSBAND = 0.8


@dataclass(frozen=True)
class Plan:
    fs: float = 4915.2           # RF-ADC rate
    decim: int = 16              # in the converter
    nco: float = 1228.8          # the RF frequency that lands at 0 Hz
    spc: int = 1                 # complex samples per fabric clock
    then: int = 1                # further decimation in the fabric
    part: str = "XCZU48DR"
    tile: int = 2                # tile 226 is the third of 224 to 227: ADC2 in the IP
    block: int = 1               # the second converter in the tile. Tile 2 block 1 is ADC_A on the 4x2

    @property
    def rate(self) -> float:
        return self.fs / self.decim

    @property
    def clock(self) -> float:
        return self.rate / self.spc

    @property
    def band(self) -> tuple[float, float]:
        half = PASSBAND * self.rate / 2
        return self.nco - half, self.nco + half

    def problems(self) -> list[str]:
        out = []
        if self.part in ADC_RANGE:
            lo, hi = ADC_RANGE[self.part]
            if not lo <= self.fs <= hi:
                out.append(f"{self.fs:g} MSPS is outside the {self.part}'s RF-ADC range, {lo} to {hi}")
        if self.part != "none":
            if self.decim not in DECIMATION:
                out.append(f"the converter cannot decimate by {self.decim}")
            zone = self.fs / 2
            if int(self.band[0] // zone) != int(self.band[1] // zone):
                out.append(f"the band {self.band[0]:.2f} to {self.band[1]:.2f} MHz crosses a Nyquist zone edge")
        return out

    def lines(self) -> list[str]:
        out = [f"{'RF-ADC':<26}{self.fs:>10.2f} MSPS  real"]
        out.append(f"{'mixer and decimate by ' + str(self.decim):<26}{self.rate:>10.2f} MSPS  complex, "
                   f"{self.nco:g} MHz at 0 Hz")
        if self.then > 1:
            out.append(f"{'decimate by ' + str(self.then):<26}{self.rate / self.then:>10.2f} MSPS")
        out.append(f"{'fabric clock':<26}{self.clock:>10.2f} MHz   {self.spc} complex sample"
                   f"{'s' if self.spc > 1 else ''} per clock")
        if self.part != "none":
            out.append(f"{'usable band':<26}{self.band[0]:>10.2f} to {self.band[1]:.2f} MHz")
        return out


def read_tcl(text: str) -> dict[str, str]:
    """CONFIG.NAME {value} pairs, from set_property lines or -dict lists. The last one wins."""
    return {k: v.strip() for k, v in re.findall(r"CONFIG\.(\w+)\s+\{([^}]*)\}", text)}


def expected(p: Plan) -> dict[str, tuple[float | str, str]]:
    """What the converter's Tcl must say for this plan, and what it means if it does not."""
    t, ch = p.tile, f"{p.tile}{2 * p.block}"      # a dual tile's two converters are slices 0 and 2
    return {
        f"ADC_Slice{ch}_Enable": ("true", "the wrong converter is on: check which SMA this is"),
        f"ADC{t}_Sampling_Rate": (p.fs / 1000, "the property is in GSPS"),
        f"ADC_Decimation_Mode{ch}": (p.decim, "every rate after the converter is off by this ratio"),
        f"ADC_Data_Width{ch}": (p.spc, "samples per clock: the stream is not the width your DSP expects"),
        f"ADC{t}_Outclk_Freq": (p.clock, "the fabric clock the DSP will really get"),
        f"ADC_Mixer_Type{ch}": (2, "2 is the fine mixer; without it the NCO does nothing"),
        f"ADC_NCO_Freq{ch}": (-p.nco / 1000, "GHz, and negative to bring a band down to 0 Hz"),
    }


def compare(p: Plan, tcl: dict[str, str]) -> list[str]:
    out = []
    for name, (want, meaning) in expected(p).items():
        got = tcl.get(name)
        if got is None:
            out.append(f"MISSING  {name}: expected {want}. Left at its default, or set by software at run time")
        elif isinstance(want, str):
            if got.lower() != want:
                out.append(f"DIFFERS  {name}: {got}, expected {want}. {meaning[0].upper() + meaning[1:]}")
        elif abs(float(got) - want) > 1e-6 * max(1.0, abs(want)):
            out.append(f"DIFFERS  {name}: {got}, expected {want:g}. {meaning[0].upper() + meaning[1:]}")
    return out


def main(argv: list[str] | None = None) -> int:
    d = Plan()
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--fs", type=float, default=d.fs)
    ap.add_argument("--decim", type=int, default=d.decim)
    ap.add_argument("--then", type=int, default=d.then, help="a second decimation, in the fabric")
    ap.add_argument("--nco", type=float, default=d.nco)
    ap.add_argument("--spc", type=int, default=d.spc, help="complex samples per fabric clock")
    ap.add_argument("--part", default=d.part, help="XCZU48DR (4x2, ZCU208), XCZU49DR (ZCU216) or none")
    ap.add_argument("--tcl", type=Path, help="a Tcl file with the converter's settings")
    a = ap.parse_args(argv)
    p = Plan(fs=a.fs, decim=a.decim, nco=a.nco, spc=a.spc, then=a.then, part=a.part)
    print("\n".join(p.lines()))
    bad = p.problems()
    if a.tcl:
        found = compare(p, read_tcl(a.tcl.read_text(encoding="utf-8")))
        bad += found
        if not found:
            print(f"{a.tcl} matches the plan")
    for line in bad:
        print(line)
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
