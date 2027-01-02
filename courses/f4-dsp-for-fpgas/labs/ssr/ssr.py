#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Samples in words: pack, unpack, scramble, and the lines a wrong lane order makes.

    python3 ssr.py                            a tone through 8 lanes in the right order
    python3 ssr.py --order 7,6,5,4,3,2,1,0    the same tone with the lanes reversed
    python3 ssr.py --order 1,0,2,3,4,5,6,7 --tone 100

Lane 0 is the oldest sample and sits in the lowest bits, the order the RF-ADC uses.
Everything here is simulated. F4 module 10.
"""
from __future__ import annotations

import argparse

import numpy as np

FS = 2457.6          # MSPS complex, as the base overlay delivers it: 8 samples per 307.2 MHz clock


def pack(x: np.ndarray, lanes: int, width: int = 16) -> list[int]:
    """Samples to words. Sample 0 goes to bits width-1..0 of word 0."""
    mask = (1 << width) - 1
    rows = np.asarray(x, dtype=np.int64).reshape(-1, lanes)
    return [sum((int(v) & mask) << (k * width) for k, v in enumerate(row)) for row in rows]


def unpack(words: list[int], lanes: int, width: int = 16) -> np.ndarray:
    """Words back to samples, oldest first."""
    mask, half = (1 << width) - 1, 1 << (width - 1)
    out = [(w >> (k * width)) & mask for w in words for k in range(lanes)]
    return np.array([v - (mask + 1) if v >= half else v for v in out], dtype=np.int64)


def scramble(x: np.ndarray, order: list[int]) -> np.ndarray:
    """What you read when lane k of your design holds what was sent on lane order[k]."""
    return np.asarray(x).reshape(-1, len(order))[:, order].ravel()


def predicted(order: list[int], f: float, fs: float = FS) -> list[tuple[float, float]]:
    """(MHz, dB relative to the sent tone) of every line, from the order alone.

    Sample n arrives as sample n + d[n mod L], with d[k] = order[k] - k. For a tone that is a
    multiplier exp(j w d) that repeats every L samples, and its L Fourier coefficients are the lines.
    """
    lanes = len(order)
    d = np.array(order) - np.arange(lanes)
    c = np.fft.fft(np.exp(2j * np.pi * f / fs * d)) / lanes
    at = (f + np.arange(lanes) * fs / lanes + fs / 2) % fs - fs / 2
    return sorted(((float(a), float(20 * np.log10(abs(v) + 1e-12))) for a, v in zip(at, c)), key=lambda t: -t[1])


def spectrum(x: np.ndarray, fs: float = FS) -> tuple[np.ndarray, np.ndarray]:
    w = np.hanning(len(x) + 1)[:-1]
    s = np.fft.fftshift(np.fft.fft(x * w)) / w.sum()
    return np.fft.fftshift(np.fft.fftfreq(len(x), 1 / fs)), 20 * np.log10(np.abs(s) + 1e-12)


def tone(f: float, n: int = 4096, dbfs: float = -6.0, noise_dbfs: float = -60.0) -> np.ndarray:
    rng = np.random.default_rng(10)
    x = 10 ** (dbfs / 20) * np.exp(2j * np.pi * f / FS * np.arange(n))
    return x + 10 ** (noise_dbfs / 20) / np.sqrt(2) * (rng.normal(size=n) + 1j * rng.normal(size=n))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--order", default="0,1,2,3,4,5,6,7")
    ap.add_argument("--tone", type=float, default=600.0, help="MHz, rounded to a 600 kHz bin")
    a = ap.parse_args()
    order = [int(v) for v in a.order.split(",")]
    assert sorted(order) == list(range(len(order))), "the order must use every lane once"
    f = round(a.tone / 0.6) * 0.6
    fr, s = spectrum(scramble(tone(f), order))
    print(f"tone sent at {f:+.1f} MHz, -6.0 dBFS; lanes read in the order {a.order}")
    for at, rel in predicted(order, f):
        k = int(np.argmin(np.abs(fr - at)))
        if rel > -80:
            print(f"{at:+8.1f} MHz   predicted {rel - 6:6.1f} dBFS   measured {s[k]:6.1f} dBFS")


if __name__ == "__main__":
    main()
