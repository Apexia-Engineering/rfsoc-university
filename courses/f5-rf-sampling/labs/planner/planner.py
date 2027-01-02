#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""A frequency planner for one RF-ADC, as in F5 module 6.

    python3 planner.py --band 3400 3600                 plan a band at 4915.2 MSPS
    python3 planner.py --band 3400 3600 --fs 4423.68    the same band at another rate
    python3 planner.py --band 3400 3600 --search        rank every rate the tile's PLL can make
    python3 planner.py --band 3400 3600 --external-clock    no PLL, so no reference spurs

It folds the band into the first Nyquist zone, folds every spur the converter makes from that band,
and reports the spurs that land back inside it. Frequencies in MHz. Spur sizes are DS926 typical
values for a dual-tile Gen 3 RF-ADC near full scale, clocked by its own PLL. Pure Python.
"""
from __future__ import annotations

import argparse
import math
import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))    # labs/, for ds926.py
import ds926  # noqa: E402

FS, REF = 4915.2, 491.52
FS_MAX, FS_MIN = 5000.0, 1000.0                 # dual-tile Gen 3 RF-ADC, DS926
VCO_MIN, VCO_MAX = 8500.0, 13200.0              # RF-ADC PLL, PG269
DECIMATIONS = (1, 2, 3, 4, 5, 6, 8, 10, 12, 16, 20, 24, 40)
PASSBAND = 0.8                                  # of the decimated Nyquist band
SUB_ADCS = 8                                    # 8 in a dual tile, 4 in a quad tile

Span = tuple[float, float]


def fold_span(lo: float, hi: float, fs: float = FS) -> list[Span]:
    """The parts of 0 to fs/2 that the input span lo to hi lands on. A span that crosses a zone edge
    folds back on itself, so it is cut at the edges first and each part is folded alone."""
    half = fs / 2
    if hi <= 0:                                         # a real signal looks the same at -f
        lo, hi = -hi, -lo
    elif lo < 0:
        return sorted(fold_span(0, hi, fs) + fold_span(0, -lo, fs))
    cuts = [lo] + [k * half for k in range(math.floor(lo / half) + 1, math.ceil(hi / half))] + [hi]
    out = []
    for a, b in zip(cuts, cuts[1:]):
        z = math.floor((a + b) / 2 / half)              # 0 for zone 1
        fa, fb = a - z * half, b - z * half
        out.append((fa, fb) if z % 2 == 0 else (half - fb, half - fa))
    return sorted(out)


def overlap(a: Span, b: Span) -> Span | None:
    lo, hi = max(a[0], b[0]), min(a[1], b[1])
    return (lo, hi) if hi > lo else None


@dataclass(frozen=True)
class Spur:
    name: str
    level: float                # typical: dBc, or dBFS for the offset spurs
    unit: str
    lands: tuple[Span, ...]     # where, in the first zone
    hits: tuple[Span, ...]      # the parts inside the wanted band


def spurs(lo: float, hi: float, fs: float = FS, ref: float | None = REF, m: int = SUB_ADCS) -> list[Spur]:
    """Every spur the RF-ADC makes from signals in the band, and how much of it lands in the band.

    `ref` is the tile PLL's reference. Give None for an external sample clock. DS926 puts reference
    spurs at every multiple of the reference from the clock and names no last one. Offsets beyond fs/2
    fold back like anything else, so every multiple below fs is counted here."""
    wanted = fold_span(lo, hi, fs)
    mid = (lo + hi) / 2
    todo = [("HD2", ds926.at(ds926.HD2, mid), "dBc", (2 * lo, 2 * hi)),
            ("HD3", ds926.at(ds926.HD3, mid), "dBc", (3 * lo, 3 * hi))]
    for k in range(1, m):
        step = f"f + {k} fs/{m}" if k <= m // 2 else f"f - {m - k} fs/{m}"
        todo.append((f"interleaving, {step}", ds926.at(ds926.GTIS, mid), "dBc", (lo + k * fs / m, hi + k * fs / m)))
    for k in range(1, math.ceil(fs / ref)) if ref else ():          # the PLL's reference leaks into the clock
        for sign in (1, -1):
            todo.append((f"PLL reference, f {'+' if sign > 0 else '-'} {k} x {ref:g} MHz", ds926.ref_spur_dbc(mid, k * ref), "dBc",
                         (lo + sign * k * ref, hi + sign * k * ref)))
    for k in range(1, m // 2 + 1):
        todo.append((f"offset line, {k} fs/{m}", ds926.at(ds926.OIS_DBFS, mid), "dBFS", (k * fs / m, k * fs / m)))
    out = []
    for name, level, unit, span in todo:
        if span[0] == span[1]:                          # a line, not a band
            f = span[0]
            lands: list[Span] = [(f, f)]
            hits = [(f, f) for w in wanted if w[0] <= f <= w[1]]
        else:
            lands = fold_span(*span, fs)
            hits = [o for s in lands for w in wanted if (o := overlap(s, w))]
            same = [(round(a, 3), round(b, 3)) for a, b in lands]
            if any(s.level >= level and s.name.split(",")[0] == name.split(",")[0]
                   and [(round(a, 3), round(b, 3)) for a, b in s.lands] == same for s in out):
                continue                                # two steps that fold to the same place: keep the bigger
        out.append(Spur(name, level, unit, tuple(lands), tuple(hits)))
    return out


def filter_ratio(lo: float, hi: float, fs: float = FS) -> float:
    """How sharp the analog filter must be: the distance from the band's centre to the nearest
    frequency that folds onto the band, over half the bandwidth. Below 1 no filter can work."""
    half = fs / 2
    z = math.floor((lo + hi) / 2 / half)
    below, above = z * half, (z + 1) * half             # the zone's edges
    mid, hb = (lo + hi) / 2, (hi - lo) / 2
    reject = [2 * above - hi]                           # the mirror image of the top edge
    if z > 0:
        reject.append(2 * below - lo)                   # and of the bottom edge
    return min(abs(r - mid) for r in reject) / hb


def bandpass_ratio(lo: float, hi: float, f: float) -> float:
    """The same distance as a real band-pass filter for lo to hi sees it. Its response is symmetric
    about the geometric centre f0 on a log scale: f and f0^2 / f are stopped equally well. So it falls
    faster below the band than above it. Close to filter_ratio's measure for a narrow band only."""
    f0 = math.sqrt(lo * hi)
    return abs(f / f0 - f0 / max(f, 1e-3 * f0)) * f0 / (hi - lo)


def filter_sections(ratio: float, rejection_db: float = 60.0, ripple_db: float = 0.1) -> float:
    """Resonators a Chebyshev band-pass filter needs for that rejection at that ratio."""
    if ratio <= 1:
        return math.inf
    e2 = 10 ** (ripple_db / 10) - 1
    return math.acosh(math.sqrt((10 ** (rejection_db / 10) - 1) / e2)) / math.acosh(ratio)


def pll_rates(ref: float = REF) -> dict[float, tuple[int, int]]:
    """Every RF-ADC sample rate the tile PLL can make from `ref` with R = 1: {fs: (N, M)}."""
    out: dict[float, tuple[int, int]] = {}
    for m in (2, 3, *range(4, 65, 2)):
        for n in range(13, 161):
            vco = ref * n
            fs = vco / m
            if VCO_MIN <= vco <= VCO_MAX and FS_MIN <= fs <= FS_MAX:
                out.setdefault(round(fs, 6), (n, m))
    return out


@dataclass(frozen=True)
class Plan:
    lo: float
    hi: float
    fs: float
    zone: int
    lands: tuple[Span, ...]
    mirrored: bool
    ratio: float                # filter_ratio
    sections: float
    nco: float                  # where the DDC's oscillator goes, in the first zone
    decimation: int | None
    calibration: str
    spurs: tuple[Spur, ...]

    @property
    def one_zone(self) -> bool:
        return len(self.lands) == 1

    @property
    def in_band(self) -> list[Spur]:
        return [s for s in self.spurs if s.hits]

    @property
    def worst(self) -> float:
        """Typical level of the biggest spur that lands in the band."""
        return max((s.level for s in self.in_band), default=-300.0)

    @property
    def own(self) -> Spur | None:
        """The biggest in-band spur the converter makes itself, with any clock."""
        return max((s for s in self.in_band if not s.name.startswith("PLL")), key=lambda s: s.level, default=None)

    @property
    def clock(self) -> Spur | None:
        """The biggest in-band spur that comes from the PLL's reference."""
        return max((s for s in self.in_band if s.name.startswith("PLL")), key=lambda s: s.level, default=None)


def plan(lo: float, hi: float, fs: float = FS, ref: float | None = REF) -> Plan:
    if not 0 < lo < hi:
        raise ValueError("give the band as its low edge, then its high edge")
    lands = fold_span(lo, hi, fs)
    z = math.floor((lo + hi) / fs) + 1
    a, b = lands[0][0], lands[-1][1]
    width = hi - lo
    dec = max((d for d in DECIMATIONS if PASSBAND * fs / d >= width), default=None)
    edge = 0.4 * fs
    cal = "mode 2" if b <= edge else "mode 1" if a >= edge else "AutoCal: the band crosses 0.4 fs"
    ratio = filter_ratio(lo, hi, fs)
    return Plan(lo, hi, fs, z, tuple(lands), z % 2 == 0, ratio, filter_sections(ratio), (a + b) / 2, dec, cal,
                tuple(spurs(lo, hi, fs, ref)))


def report(p: Plan) -> str:
    if not p.one_zone:
        return (f"{p.lo:.1f} to {p.hi:.1f} MHz at {p.fs:.2f} MSPS: the band crosses a Nyquist zone edge, so it folds "
                "onto itself. No filter can undo that. Choose another rate.")
    a, b = p.lands[0]
    out = [f"{p.lo:.1f} to {p.hi:.1f} MHz at {p.fs:.2f} MSPS",
           f"  zone {p.zone}, lands at {a:.1f} to {b:.1f} MHz{', mirrored' if p.mirrored else ''}",
           f"  filter: ratio {p.ratio:.2f}, about {math.ceil(p.sections)} resonators for 60 dB",
           f"  DDC: NCO at {p.nco:.1f} MHz, decimate by {p.decimation} to {p.fs / p.decimation:.2f} MSPS complex"
           if p.decimation else "  DDC: the band is too wide to decimate",
           f"  calibration: {p.calibration}"]
    if not p.in_band:
        out.append("  no HD2, HD3, interleaving or PLL reference spur of the band lands in the band")
    for s in sorted(p.in_band, key=lambda s: -s.level):
        where = ", ".join(f"{x:.1f} MHz" if x == y else f"{x:.1f} to {y:.1f} MHz" for x, y in s.hits)
        out.append(f"  IN BAND  {s.name}: {where}, typically {s.level:.0f} {s.unit}")
    return "\n".join(out)


def search(lo: float, hi: float, ref: float = REF, min_ratio: float = 1.3) -> list[Plan]:
    """Plans for every PLL rate that keeps the band in one zone with room for a filter, best first:
    the smallest in-band spur wins, then the smallest of the converter's own, then the easiest filter.
    Spurs are counted with the PLL on."""
    plans = [plan(lo, hi, fs, ref) for fs in pll_rates(ref)]
    plans = [p for p in plans if p.one_zone and p.ratio >= min_ratio]
    return sorted(plans, key=lambda p: (round(p.worst), round(p.own.level) if p.own else -300, -p.ratio))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--band", nargs=2, type=float, required=True, metavar=("LOW", "HIGH"))
    ap.add_argument("--fs", type=float, default=FS, help=f"sample rate, MSPS (default {FS})")
    ap.add_argument("--ref", type=float, default=REF, help=f"tile PLL reference, MHz (default {REF})")
    ap.add_argument("--external-clock", action="store_true", help="the sample clock comes from outside: no PLL spurs")
    ap.add_argument("--search", action="store_true", help="rank every sample rate the PLL can make")
    args = ap.parse_args(argv)
    if not args.search:
        print(report(plan(*args.band, args.fs, None if args.external_clock else args.ref)))
        return 0
    if args.external_clock:
        ap.error("--search goes through the rates the tile's PLL can make; with an external clock, try --fs")
    rates = pll_rates(args.ref)
    found = search(*args.band, args.ref)
    print(f"{len(rates)} rates from a {args.ref} MHz reference, {len(found)} usable. Best first:")
    print("     fs MSPS    N   M  zone   lands at, MHz      filter ratio   clock spur   converter's own biggest")
    for p in found[:8]:
        n, m = rates[round(p.fs, 6)]
        clock = f"{p.clock.level:.0f} dBc" if p.clock else "none"
        own = f"{p.own.level:.0f} {p.own.unit}, {p.own.name}" if p.own else "none"
        print(f"  {p.fs:9.2f}  {n:3d}  {m:2d}  {p.zone:4d}   {p.lands[0][0]:6.1f} to {p.lands[0][1]:6.1f}   {p.ratio:12.2f}   {clock:>10}   {own}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
