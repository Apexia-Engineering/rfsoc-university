#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Where the bytes and the time of one dashboard frame go.

    python3 budget.py                      the arithmetic, then timings on this machine
    python3 budget.py --fps 10 --points 4096
    python3 budget.py --no-measure         the arithmetic only

The timings are for the machine you run it on. Run it on the board too: its processor is slower
than a laptop's, and the difference is the point.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import timeit
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent / os.environ.get("C110_SRC", "solution")))
import thin  # noqa: E402

FS = 307.2e6            # complex samples per second in the 110 overlays
NFFT = 4096
BYTES_PER_SAMPLE = 4    # 16-bit I and 16-bit Q


def coverage(fps: float, averages: int = 1, nfft: int = NFFT, fs: float = FS) -> float:
    """Fraction of the time that the display's data was really being sampled."""
    return min(1.0, fps * averages * nfft / fs)


def catch_per_second(fps: float, burst_s: float, averages: int = 1, nfft: int = NFFT, fs: float = FS) -> float:
    """Chance, each second, that a frame overlaps a burst that comes once a second at a random time."""
    return min(1.0, fps * (burst_s + averages * nfft / fs))


def rates(fps: float, points: int) -> list[tuple[str, float]]:
    """(what, bytes per second)"""
    return [
        ("RF-ADC, real, 4915.2 MSPS", 4915.2e6 * 2),
        ("after decimation by 16", FS * BYTES_PER_SAMPLE),
        ("128-bit HP port at 310 MHz, at most", 310e6 * 16),
        ("gigabit Ethernet, at most", 1e9 / 8),
        (f"{fps:g} spectra a second, {NFFT} bins as 64-bit numbers", fps * NFFT * 8),
        (f"{fps:g} plots a second, {points} points, x and y as 32-bit numbers", fps * points * 2 * 4),
    ]


def measure(points: int, repeat: int = 200) -> list[tuple[str, float, int]]:
    """(step, milliseconds, bytes it hands on)"""
    rng = np.random.default_rng(1)
    x = (rng.standard_normal((NFFT, 2)) * 1000).astype(np.int16)
    w = np.hanning(NFFT + 1)[:-1]
    mhz = np.linspace(1075.2, 1382.4, NFFT, endpoint=False).astype(np.float32)

    def spectrum():
        z = x.astype(np.float32).view(np.complex64)[:, 0]
        return 10 * np.log10(np.abs(np.fft.fftshift(np.fft.fft(z * w))) ** 2 + 1e-30)
    db = spectrum().astype(np.float32)
    px, py = thin.thin_peak(mhz, db, points)
    text_full = json.dumps({"x": mhz.tolist(), "y": db.tolist()})
    text_thin = json.dumps({"x": px.tolist(), "y": py.tolist()})

    def ms(f):
        return 1000 * min(timeit.repeat(f, number=repeat, repeat=3)) / repeat
    return [
        ("window, FFT and log in NumPy", ms(spectrum), db.nbytes),
        (f"thin {NFFT} bins to {len(py)}", ms(lambda: thin.thin_peak(mhz, db, points)), px.nbytes + py.nbytes),
        (f"{NFFT} points written as JSON text", ms(lambda: json.dumps({"x": mhz.tolist(), "y": db.tolist()})), len(text_full)),
        (f"{len(py)} points written as JSON text", ms(lambda: json.dumps({"x": px.tolist(), "y": py.tolist()})), len(text_thin)),
        (f"{len(py)} points as raw 32-bit numbers", ms(lambda: px.tobytes() + py.tobytes()), px.nbytes + py.nbytes),
    ]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--fps", type=float, default=30)
    ap.add_argument("--points", type=int, default=1024)
    ap.add_argument("--no-measure", action="store_true")
    a = ap.parse_args()
    print(f"one frame of {NFFT} samples lasts {NFFT / FS * 1e6:.2f} us; "
          f"at {a.fps:g} frames a second you have {1000 / a.fps:.1f} ms for each")
    for n in (1, 64, 1024, 2048):
        print(f"  {n:5d} averages a frame: {n * NFFT / FS * 1e3:7.3f} ms of signal, "
              f"{100 * coverage(a.fps, n):7.3f} % of the time covered")
    print()
    for what, rate in rates(a.fps, a.points):
        print(f"  {rate / 1e6:10.2f} MB/s   {what}")
    if not a.no_measure:
        print()
        for what, t, size in measure(a.points):
            print(f"  {t:8.3f} ms  {size:8d} bytes   {what}")


if __name__ == "__main__":
    main()
