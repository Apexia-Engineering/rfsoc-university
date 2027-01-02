#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Spur hunt: name every line in a spectrum by making it move, as in F5 module 5.

    python3 spur_hunt.py             what each line does when the input or the clock changes
    python3 spur_hunt.py --answers   the same table, with what makes each line
    python3 spur_hunt.py --where 1300        where the spurs of a 1300 MHz tone will land

The RF-ADC here is a model. Its spurs follow the real rules, with sizes made a little larger than
a Gen 3 RF-ADC's so that they stand clear of the noise. Frequencies in MHz. Needs NumPy.
"""
from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))    # labs/, for rfs.py
import rfs  # noqa: E402

M = 8                       # sub-ADCs in a dual-tile RF-ADC (4 in a quad tile)
TONE, LEVEL = 1300.0, -3.0  # the signal the learner controls
MOVE, DROP = 10.0, 5.0      # the two nudges: MHz up, dB down
FS2 = 4423.68               # the other sample rate
OUTSIDE = [(2140.0, -72.0), (3550.0, -78.0)]    # signals from outside that leak in: MHz, dBFS
N, AVERAGES = 1 << 16, 4


def mystery(fs: float = rfs.FS) -> rfs.Adc:
    """The model under test: everything that can make a spur, all at once."""
    rng = np.random.default_rng(5)
    return rfs.Adc(fs=fs, bits=14, nsd=-154.0, jitter_fs=50.0, hd2=-64.0, hd3=-60.0,
                   offsets=1.6e-4 * rng.standard_normal(M),
                   gains=1 + 1.5e-4 * rng.standard_normal(M),
                   skews_fs=20.0 * rng.standard_normal(M), seed=3)


def capture(tone: float | None, level: float = LEVEL, fs: float = rfs.FS) -> np.ndarray:
    tones = list(OUTSIDE)
    if tone is not None:
        tones.append((tone, level))
    return mystery(fs).sample([(rfs.on_bin(f, fs, N), lv) for f, lv in tones], N * AVERAGES)


def lines(x: np.ndarray, fs: float = rfs.FS, above_floor_db: float = 9.0) -> list[tuple[float, float]]:
    """(MHz, dBFS) of every line that stands clear of the noise, strongest first."""
    _, p = rfs.spectrum(x, AVERAGES)
    floor = float(np.median(p)) * 1.1
    left = p.copy()
    left[:rfs.LOBE + 1] = 0                             # DC is a bias voltage, not a spur
    out = []
    while True:
        k = int(np.argmax(left))
        if rfs.db(left[k]) < rfs.db(floor) + above_floor_db:
            return out
        out.append((k * fs / N, float(rfs.db(p[k]))))
        left[max(k - 8, 0):k + 9] = 0


def spur_positions(f: float, fs: float = rfs.FS, m: int = M) -> list[tuple[str, int, int, float]]:
    """(name, multiple of f, multiple of fs/m, where it lands) for the spurs an RF-ADC makes itself."""
    out = []
    for order, name in ((2, "HD2"), (3, "HD3")):
        out.append((name, order, 0, rfs.fold(order * f, fs)))
    for k in range(1, m // 2 + 1):
        out.append((f"offset spur, {k} fs/{m}", 0, k, rfs.fold(k * fs / m, fs)))
    for k in range(1, m):                               # k and m - k are the same step up and down
        step = f"f + {k} fs/{m}" if k <= m // 2 else f"f - {m - k} fs/{m}"
        out.append((f"gain or time spur, {step}", 1, k, rfs.fold(f + k * fs / m, fs)))
    return out


@dataclass
class Row:
    mhz: float
    dbfs: float
    moves: float | None         # MHz, when the tone moves up by MOVE
    drops: float | None         # dB, when the tone drops by DROP
    tone_off: bool              # still there with no tone at all
    at_fs2: float | None        # where it is at FS2, for lines that do not follow the tone
    answer: str = ""


def near(found: list[tuple[float, float]], f: float, tol: float = 0.16) -> tuple[float, float] | None:
    hits = [x for x in found if abs(x[0] - f) <= tol]
    return min(hits, key=lambda x: abs(x[0] - f)) if hits else None


def name_line(f: float, tone: float, moved: float | None) -> str:
    """Which rule puts a line at f now, and where the nudged capture has it?"""
    if abs(f - rfs.fold(tone)) < 0.16:
        return "the tone itself"
    after = {(n, k): p for n, m, k, p in spur_positions(tone + MOVE)}
    for name, _, k, pos in spur_positions(tone):
        if abs(pos - f) < 0.16 and moved is not None and abs(after[name, k] - (f + moved)) < 0.3:
            return name
    return "from outside the converter"


def hunt() -> list[Row]:
    base = lines(capture(TONE))
    up = lines(capture(TONE + MOVE))
    down = lines(capture(TONE, LEVEL - DROP))
    off = lines(capture(None))
    other = lines(capture(None, fs=FS2), FS2)
    rows = []
    for f, lv in base:
        # Try the moves a line can make, smallest first: 0, 1, 2 or 3 times the nudge, either way.
        moves = None
        for d in (0, 1, -1, 2, -2, 3, -3):
            hit = near(up, f + d * MOVE)
            if hit and abs(hit[1] - lv) < 3:
                moves = d * MOVE
                break
        weaker = near(down, f)
        here_off = near(off, f) is not None
        at2 = None
        if here_off:
            for guess in (f, f * FS2 / rfs.FS, FS2 - (rfs.FS - f)):
                if near(other, guess):
                    at2 = guess
                    break
        rows.append(Row(f, lv, moves, weaker[1] - lv if weaker else None, here_off, at2, name_line(f, TONE, moves)))
    return sorted(rows, key=lambda r: r.mhz)


def table(rows: list[Row], answers: bool = False) -> str:
    out = [f"{TONE:.0f} MHz tone at {LEVEL:.0f} dBFS, {rfs.FS:.1f} MSPS. Then: tone {MOVE:.0f} MHz higher, tone "
           f"{DROP:.0f} dB lower, tone off, {FS2:.2f} MSPS.",
           "     MHz    dBFS   tone +10 MHz   tone -5 dB   tone off   at 4423.68" + ("   what it is" if answers else "")]
    for r in rows:
        moves = "stays" if r.moves == 0 else "?" if r.moves is None else f"{r.moves:+.0f} MHz"
        drop = "too weak" if r.drops is None else f"{r.drops:+.0f} dB"
        at2 = "" if r.at_fs2 is None else f"{r.at_fs2:.1f}"
        line = f"{r.mhz:8.1f}  {r.dbfs:6.1f}   {moves:>12}   {drop:>10}   {'still there' if r.tone_off else 'gone':>11}   {at2:>7}"
        out.append((line + (f"   {r.answer}" if answers else "")).rstrip())
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--answers", action="store_true")
    ap.add_argument("--where", type=float, metavar="MHZ", help="list where this tone's spurs will land")
    args = ap.parse_args(argv)
    if args.where is not None:
        for name, _, _, pos in sorted(spur_positions(args.where), key=lambda s: s[3]):
            print(f"{pos:8.1f} MHz   {name}")
        return 0
    print(table(hunt(), args.answers))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
