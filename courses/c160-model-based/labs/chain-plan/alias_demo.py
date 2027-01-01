#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""One tone outside the band, through a decimator without a filter and through one with a filter.

The chain is the capstone's: 4915.2 MSPS real, mixed by -1228.8 MHz, every 16th sample kept. The
tone is at 1428.8 MHz, 200 MHz above the centre, where the RFSoC's own filter is at least 89 dB down.

    python3 alias_demo.py
"""
from __future__ import annotations

import numpy as np
from scipy.signal import firwin

from chain_plan import Plan

N = 4096
TONE, AMPLITUDE = 1428.8, 0.5


def chain(p: Plan, tone: float, with_filter: bool) -> np.ndarray:
    """N complex samples at the output rate, from a real tone at the ADC."""
    n = np.arange(p.decim * (N + 128))
    x = AMPLITUDE * np.cos(2 * np.pi * tone / p.fs * n) * np.exp(-2j * np.pi * p.nco / p.fs * n)
    if with_filter:                    # a stand-in for the converter's filter, not a copy of it
        half = p.rate / 2
        x = np.convolve(x, firwin(1025, half, fs=p.fs, window=("kaiser", 9.0)), "same")
    return x[:: p.decim][64:64 + N]


def level(y: np.ndarray, p: Plan, mhz: float) -> tuple[float, float]:
    """The strongest bin within 1 MHz of a frequency: where it is, and dBFS after a Hann window."""
    w = 0.5 - 0.5 * np.cos(2 * np.pi * np.arange(N) / N)
    db = 20 * np.log10(np.abs(np.fft.fftshift(np.fft.fft(y * w))) / w.sum() + 1e-12)
    f = (np.arange(N) - N // 2) * p.rate / N + p.nco
    near = np.flatnonzero(np.abs(f - mhz) < 1.0)
    k = near[np.argmax(db[near])]
    return float(f[k]), float(db[k])


def images(p: Plan, tone: float) -> list[float]:
    """Where the tone and its negative-frequency twin land after the rate change."""
    def fold(offset):
        return p.nco + (offset + p.rate / 2) % p.rate - p.rate / 2
    return sorted(fold(s * tone - p.nco) for s in (1, -1))


def main() -> int:
    p = Plan()
    print(f"input      {TONE} MHz, {20 * np.log10(AMPLITUDE):.1f} dBFS at the ADC")
    for name, filtered in (("no filter", False), ("filter", True)):
        y = chain(p, TONE, filtered)
        for mhz in images(p, TONE):
            f, db = level(y, p, mhz)
            print(f"{name:<11}{f:.1f} MHz {db:>7.1f} dBFS   (centre {f - p.nco:+.1f})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
