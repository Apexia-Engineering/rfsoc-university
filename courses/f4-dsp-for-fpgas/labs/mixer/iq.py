#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Make I/Q data with a known fault, and print the lines its spectrum shows.

    python3 iq.py                     a healthy capture: +30 MHz and +60 MHz
    python3 iq.py --fault swap        the same capture with one fault
    python3 iq.py --list              the faults this script can make
    python3 iq.py --irr 0.5 3         image rejection for 0.5 dB and 3 degrees

Everything here is simulated. F4 module 7 uses the output.
"""
from __future__ import annotations

import argparse

import numpy as np

FS = 307.2e6                                  # complex samples per second
N = 4096                                      # 75 kHz bins, so both tones sit on a bin
TONES = [(30.0e6, -10.0), (60.0e6, -25.0)]    # (Hz, dBFS)
NOISE_DBFS = -70.0                            # total noise power, over the whole band


def rotate(f: float, n: int = N, fs: float = FS) -> np.ndarray:
    """A complex tone of amplitude 1. Negative f turns the other way."""
    return np.exp(2j * np.pi * f / fs * np.arange(n))


def healthy(n: int = N, seed: int = 7) -> np.ndarray:
    rng = np.random.default_rng(seed)
    x = sum(10 ** (a / 20) * rotate(f, n) for f, a in TONES)
    sigma = 10 ** (NOISE_DBFS / 20) / np.sqrt(2)
    return x + sigma * (rng.standard_normal(n) + 1j * rng.standard_normal(n))


def imbalance(x: np.ndarray, gain_db: float, phase_deg: float) -> np.ndarray:
    """What a quadrature stage with unequal arms does: Q is too strong and not quite 90 degrees away."""
    g, p = 10 ** (gain_db / 20), np.radians(phase_deg)
    return x.real + 1j * g * (x.imag * np.cos(p) + x.real * np.sin(p))


FAULTS = {
    "none": lambda x: x,
    "swap": lambda x: x.imag + 1j * x.real,                      # I and Q exchanged
    "negate-q": lambda x: np.conj(x),                            # the sign of Q is wrong
    "imbalance": lambda x: imbalance(x, 0.5, 3.0),               # unequal gain, not quite 90 degrees
    "late-q": lambda x: x.real + 1j * np.roll(x.imag, 1),        # Q arrives one sample late
    "dead-q": lambda x: x.real + 0j,                             # Q is stuck at zero
    "dc": lambda x: x + 0.02,                                    # an offset on I
}


def image_rejection_db(gain_db: float, phase_deg: float) -> float:
    """Wanted tone over its image, from the gain and phase error between I and Q."""
    g, p = 10 ** (gain_db / 20), np.radians(phase_deg)
    return float(10 * np.log10((1 + 2 * g * np.cos(p) + g * g) / (1 - 2 * g * np.cos(p) + g * g)))


def spectrum(x: np.ndarray, fs: float = FS) -> tuple[np.ndarray, np.ndarray]:
    """(MHz, dBFS). 0 dBFS is a complex tone of amplitude 1."""
    w = np.hanning(len(x) + 1)[:-1]
    s = np.fft.fftshift(np.fft.fft(x * w)) / w.sum()
    return np.fft.fftshift(np.fft.fftfreq(len(x), 1e6 / fs)), 20 * np.log10(np.abs(s) + 1e-12)


def level_at(x: np.ndarray, f: float, fs: float = FS) -> float:
    """Level in dBFS of the bin at f (Hz)."""
    _, s = spectrum(x, fs)
    return float(s[(round(f / fs * len(x)) + len(x) // 2) % len(x)])


def lines(x: np.ndarray, above_db: float = 15.0) -> list[tuple[float, float]]:
    """(MHz, dBFS) of every local peak more than above_db over the average noise per bin, strongest first."""
    f, s = spectrum(x)
    floor = 10 * np.log10(np.mean(np.sort(10 ** (s / 10))[: len(s) * 9 // 10]))
    k = [i for i in range(1, len(s) - 1) if s[i] > floor + above_db and s[i] >= s[i - 1] and s[i] > s[i + 1]]
    return sorted([(float(f[i]), float(s[i])) for i in k], key=lambda t: -t[1])


def report(x: np.ndarray) -> str:
    return "\n".join(f"{f:+8.2f} MHz  {a:6.1f} dBFS" for f, a in lines(x))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fault", default="none", choices=FAULTS)
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--irr", nargs=2, type=float, metavar=("GAIN_DB", "PHASE_DEG"))
    a = ap.parse_args()
    if a.list:
        print("\n".join(FAULTS))
    elif a.irr:
        print(f"image rejection {image_rejection_db(*a.irr):.1f} dB")
    else:
        print(f"expected: +30.00 MHz at -10 dBFS, +60.00 MHz at -25 dBFS\nfault: {a.fault}")
        print(report(FAULTS[a.fault](healthy())))


if __name__ == "__main__":
    main()
