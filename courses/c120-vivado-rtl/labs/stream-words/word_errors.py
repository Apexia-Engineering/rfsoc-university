#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""What four mistakes with converter words do to the spectrum of one tone.

    python3 word_errors.py                       all of them, as a table of lines
    python3 word_errors.py --error reversed

The capture is simulated: a complex tone 200 MHz above the NCO, 2457.6 MSPS, 8 samples in each
word as in the RFSoC 4x2 base overlay, 14-bit samples with noise. Needs NumPy.
"""
from __future__ import annotations

import argparse

import numpy as np

FS, WORD = 2457.6, 8


def capture(f: float = 200.0, n: int = 32768, level_db: float = -12.0, seed: int = 3) -> np.ndarray:
    """A complex tone at f MHz from the centre, on an FFT bin, with noise, as int16 pairs would hold it."""
    rng = np.random.default_rng(seed)
    f = round(f * n / FS) * FS / n
    x = 10 ** (level_db / 20) * np.exp(2j * np.pi * f / FS * np.arange(n))
    x = x + 10 ** (-60 / 20) / np.sqrt(2) * (rng.standard_normal(n) + 1j * rng.standard_normal(n))
    return (np.round(x.real * 8192) + 1j * np.round(x.imag * 8192)) / 8192


ERRORS = {
    "none": lambda x: x,
    "reversed": lambda x: x.reshape(-1, WORD)[:, ::-1].ravel(),            # oldest sample on top
    "swapped": lambda x: x.imag + 1j * x.real,                             # Q where I belongs
    "late q": lambda x: x.real + 1j * np.roll(x.imag, 1),                  # Q one sample behind I
    "halves": lambda x: x.reshape(-1, 2, WORD // 2)[:, ::-1].ravel(),      # the two 64-bit halves changed places
}


def spectrum(x: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Offsets from the NCO in MHz, and dBFS per bin, with a Hann window."""
    w = np.hanning(len(x) + 1)[:-1]
    s = np.fft.fftshift(np.fft.fft(x * w)) / w.sum()
    return np.fft.fftshift(np.fft.fftfreq(len(x), 1 / FS)), 20 * np.log10(np.abs(s) + 1e-12)


def lines(x: np.ndarray, above: float = -50.0) -> list[tuple[float, float]]:
    """(MHz from the centre, dBFS) of each local peak above a level, strongest first."""
    f, p = spectrum(x)
    k = [i for i in range(1, len(p) - 1) if p[i] > above and p[i] >= p[i - 1] and p[i] > p[i + 1]]
    return sorted(((round(float(f[i]), 1), round(float(p[i]), 1)) for i in k), key=lambda v: -v[1])


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--error", choices=list(ERRORS))
    args = ap.parse_args()
    for name in [args.error] if args.error else ERRORS:
        found = lines(ERRORS[name](capture()))
        print(f"{name:>9}: " + ", ".join(f"{f:+.1f} MHz {p:.1f} dBFS" for f, p in found))


if __name__ == "__main__":
    main()
