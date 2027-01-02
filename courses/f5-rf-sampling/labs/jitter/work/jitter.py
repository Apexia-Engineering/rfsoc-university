#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Phase noise to jitter to SNR, as in F5 module 4.

Five functions are yours to write. Run `make test` until they pass.

    python3 jitter.py            integrate the RF-ADC PLL's phase noise from DS926, decade by decade
    python3 jitter.py --sweep    measure a model RF-ADC at six frequencies and pull its jitter out

A phase noise mask is a list of (offset in Hz, level in dBc/Hz) points, lowest offset first.
Needs NumPy for --sweep only.
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))    # labs/, for ds926.py and rfs.py
import ds926  # noqa: E402

Mask = list[tuple[float, float]]


def segment_area(f1: float, l1: float, f2: float, l2: float) -> float:
    """Area under L(f) between two mask points, in rad^2 (one sideband).

    On a log-log plot the segment is a straight line, so L(f) = a (f / f1)^s with s its slope in
    decades per decade. The integral has a closed form, except that s = -1 needs the logarithm."""
    # a is the level at f1 as a plain ratio. Mind the slope of exactly -1.
    raise NotImplementedError("segment_area")


def phase_rms(mask: Mask) -> float:
    """RMS phase in radians over the whole mask. Noise sits on both sides of the carrier."""
    # Add the areas of all segments. L(f) is one sideband: how many are there?
    raise NotImplementedError("phase_rms")


def jitter_fs(phase_rad: float, carrier_hz: float) -> float:
    """RMS jitter in femtoseconds of a carrier with that RMS phase."""
    # One full cycle is 2 pi radians and lasts one carrier period.
    raise NotImplementedError("jitter_fs")


def jitter_snr_db(f_in_hz: float, tj_fs: float) -> float:
    """The best SNR a sampler with that jitter can give a full-scale or any other sine at f_in."""
    # A timing error times the slope of the sine is a voltage error.
    raise NotImplementedError("jitter_snr_db")


def total_snr_db(*snrs_db: float) -> float:
    """SNR when several independent noises, each given as an SNR, all act at once."""
    # Powers add. Turn each SNR into a noise-to-signal ratio first.
    raise NotImplementedError("total_snr_db")


def fit_jitter(points: list[tuple[float, float]]) -> tuple[float, float]:
    """(jitter in fs, SNR without jitter in dB) from measured (f_in in Hz, SNR in dB) points.

    Noise to signal is n0 + (2 pi f tj)^2: a straight line in f squared. Fit it by least squares,
    weighting each point by its own size so every point counts the same in dB."""
    sw = swx = swy = swxx = swxy = 0.0
    for f, snr in points:
        y = 10 ** (-snr / 10)
        x = (2 * math.pi * f) ** 2
        w = 1 / y**2
        sw, swx, swy, swxx, swxy = sw + w, swx + w * x, swy + w * y, swxx + w * x * x, swxy + w * x * y
    slope = (sw * swxy - swx * swy) / (sw * swxx - swx**2)
    n0 = (swy - slope * swx) / sw
    return math.sqrt(max(slope, 0.0)) * 1e15, -10 * math.log10(n0)


def sweep(tj_fs: float = 55.0, nsd: float = ds926.NSD_IDLE, n: int = 1 << 16) -> list[tuple[float, float]]:
    """Measured (f_in, SNR) of a model RF-ADC at six input frequencies, -1 dBFS each."""
    import rfs
    out = []
    for i, f in enumerate((500, 1000, 2000, 3500, 4700, 5900)):
        f = rfs.on_bin(f, rfs.FS, n)
        adc = rfs.Adc(bits=14, nsd=nsd, jitter_fs=tj_fs, seed=i + 1)
        out.append((f * 1e6, rfs.measure(adc.sample([(f, -1.0)], n), f).snr))
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--sweep", action="store_true", help="sweep a model RF-ADC and fit its jitter")
    args = ap.parse_args(argv)
    if args.sweep:
        pts = sweep()
        for f, snr in pts:
            print(f"{f / 1e6:7.1f} MHz   SNR {snr:5.1f} dB")
        tj, floor = fit_jitter(pts)
        print(f"fit: {tj:.0f} fs of jitter, and {floor:.1f} dB of SNR with no jitter at all")
        return 0
    mask = ds926.PLL_PHASE_NOISE
    print("RF-ADC PLL phase noise, DS926 typical, normalized to a 1 GHz carrier")
    for p, q in zip(mask, mask[1:]):
        part = phase_rms([p, q])
        print(f"{p[0] / 1e3:8.0f} to {q[0] / 1e3:6.0f} kHz   {math.degrees(part) * 1000:5.1f} mdeg   {jitter_fs(part, 1e9):5.1f} fs")
    total = phase_rms(mask)
    print(f"   total, 100 kHz to 10 MHz   {math.degrees(total) * 1000:5.1f} mdeg   {jitter_fs(total, 1e9):5.1f} fs")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
