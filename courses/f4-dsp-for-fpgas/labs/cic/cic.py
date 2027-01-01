#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F4 module 4: a CIC decimator, as arithmetic, as a response and bit for bit.

    python3 cic.py                     R = 16, N = 4, 16-bit input
    python3 cic.py --rate 64 --stages 5 --band 0.1

A CIC of N stages that decimates by R is exactly an FIR filter whose impulse
response is N boxcars of length R convolved together, followed by keeping every
R-th sample. The hardware gets there with adders only.
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import fx  # noqa: E402


def gain(rate: int, stages: int) -> int:
    """Gain at 0 Hz: each stage adds up `rate` samples."""
    return rate**stages


def width(in_bits: int, rate: int, stages: int) -> int:
    """Bits every register needs: the input plus the growth, log2 of the gain, rounded up."""
    return in_bits + math.ceil(stages * math.log2(rate))


def response_db(f, rate: int, stages: int):
    """Level against 0 Hz at frequency f, where f is in units of the OUTPUT sample rate."""
    f = np.asarray(f, dtype=float)
    den = rate * np.sin(np.pi * f / rate)
    with np.errstate(divide="ignore", invalid="ignore"):
        h = np.where(np.abs(den) < 1e-15, 1.0, np.sin(np.pi * f) / den)
        return stages * 20 * np.log10(np.maximum(np.abs(h), 1e-300))


def impulse(rate: int, stages: int) -> np.ndarray:
    h = np.ones(1, dtype=np.int64)
    for _ in range(stages):
        h = np.convolve(h, np.ones(rate, dtype=np.int64))
    return h


def reference(x, rate: int, stages: int) -> np.ndarray:
    """The same outputs as the hardware, from np.convolve. No wrapping anywhere.

    Output j ends at input sample j*rate + rate - 1 - stages: the last -stages is
    the integrators' pipeline.
    """
    full = np.convolve(np.asarray(x, dtype=np.int64), impulse(rate, stages))
    return full[max(rate - 1 - stages, 0) : len(x) : rate]


def hardware(x, in_bits: int, rate: int, stages: int, acc_bits: int | None = None) -> tuple[np.ndarray, np.ndarray]:
    """(outputs, every value of the last integrator), with registers of acc_bits that wrap.

    The outputs line up with reference(); the RTL gives the same values `stages`
    output samples later, because its combs are pipelined.
    """
    w = acc_bits or width(in_bits, rate, stages)
    i = np.asarray(x, dtype=np.int64)
    for k in range(stages):
        i = fx.wrap(np.cumsum(i), w)  # wrapping once at the end of a sum equals wrapping at every step
        if k < stages - 1:
            i = np.concatenate([[0], i[:-1]])
    c = np.concatenate([[0], i[:-1]])[rate - 1 :: rate]
    for _ in range(stages):
        c = fx.wrap(c - np.concatenate([[0], c[:-1]]), w)
    return c, i


def corrector(stages: int, band: float, taps: int = 7) -> np.ndarray:
    """A short symmetric FIR at the output rate that puts back what the CIC takes from 0 to `band`.

    Its response is c0 + 2 c1 cos(2 pi f) + 2 c2 cos(4 pi f) ..., so the best coefficients
    are a least-squares fit of that sum to the inverse of the droop.
    """
    f = np.linspace(0, band, 101)
    want = 10 ** (-response_db(f, 10**6, stages) / 20)   # the droop hardly depends on the rate change
    half = taps // 2
    basis = np.cos(2 * np.pi * np.outer(f, np.arange(half + 1))) * np.where(np.arange(half + 1) == 0, 1, 2)
    c = np.linalg.lstsq(basis, want, rcond=None)[0]
    return np.concatenate([c[:0:-1], c])


def corrected_ripple_db(rate: int, stages: int, band: float, taps: int = 7) -> float:
    """Highest minus lowest gain from 0 to `band`, for the CIC and its corrector together."""
    f = np.linspace(0, band, 401)
    h = corrector(stages, band, taps)
    total = response_db(f, rate, stages) + 20 * np.log10(np.abs(np.exp(-2j * np.pi * np.outer(f, np.arange(taps))) @ h))
    return float(total.max() - total.min())


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rate", type=int, default=16)
    ap.add_argument("--stages", type=int, default=4)
    ap.add_argument("--bits", type=int, default=16)
    ap.add_argument("--band", type=float, default=0.25, help="edge of the band you keep, as a fraction of the output rate")
    a = ap.parse_args()
    print(f"CIC: decimate by {a.rate}, {a.stages} stages, {a.bits}-bit input")
    print(f"gain at 0 Hz      {gain(a.rate, a.stages)} ({20 * math.log10(gain(a.rate, a.stages)):.1f} dB)")
    print(f"register width    {width(a.bits, a.rate, a.stages)} bits")
    print(f"droop at the edge {float(response_db(a.band, a.rate, a.stages)):.2f} dB at {a.band} of the output rate")
    print(f"after correction  {corrected_ripple_db(a.rate, a.stages, a.band):.3f} dB from highest to lowest, with a 7-tap FIR at the output rate")
    print(f"worst alias       {float(response_db(1 - a.band, a.rate, a.stages)):.1f} dB, from {1 - a.band:g} of the output rate")


if __name__ == "__main__":
    main()
