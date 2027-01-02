#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Measure a delay from data, and say how much of it is pipeline and how much is the filter.

    python3 latency.py       a 65-tap filter with 4 pipeline registers, measured three ways

F4 module 9. All numbers are simulated.
"""
from __future__ import annotations

import numpy as np


def first_response(x: np.ndarray, y: np.ndarray) -> int:
    """Samples from the first non-zero input to the first non-zero output: the pipeline alone,
    when the filter's first tap is big enough to show."""
    return int(np.flatnonzero(y)[0] - np.flatnonzero(x)[0])


def peak_delay(x: np.ndarray, y: np.ndarray) -> int:
    """The shift at which y looks most like x: pipeline plus group delay. x should be noise-like."""
    n = len(x) + len(y)
    c = np.fft.ifft(np.fft.fft(y, n) * np.conj(np.fft.fft(x, n))).real
    k = int(np.argmax(np.abs(c)))
    return k if k < n // 2 else k - n


def phase_delay(y: np.ndarray, x: np.ndarray, f: float) -> float:
    """Delay in samples from the phase of one tone at f cycles per sample. Ambiguous by 1/f samples."""
    w = np.exp(-2j * np.pi * f * np.arange(len(x)))
    turn = np.angle(np.sum(x * w) * np.conj(np.sum(y * w))) / (2 * np.pi)
    return float(turn % 1 / f)


def main() -> None:
    from scipy import signal

    h = signal.remez(65, [0, 0.2, 0.25, 0.5], [1, 0], weight=[1, 20])
    pipeline = 4

    def hardware(x: np.ndarray) -> np.ndarray:
        return np.concatenate([np.zeros(pipeline), np.convolve(x, h)])[: len(x)]

    impulse = np.zeros(200)
    impulse[20] = 1.0
    noise = np.random.default_rng(9).normal(size=2000)
    tone = np.cos(2 * np.pi * 0.01 * np.arange(2000))
    print(f"impulse, first non-zero output after   {first_response(impulse, hardware(impulse)):6d} clocks")
    print(f"impulse, largest output after          {int(np.argmax(hardware(impulse))) - 20:6d} clocks")
    print(f"noise, best match at                   {peak_delay(noise, hardware(noise)):6d} clocks")
    print(f"tone at fs/100, phase says             {phase_delay(hardware(tone)[1000:], tone[1000:], 0.01):6.1f} clocks")
    tone = np.cos(2 * np.pi * 0.05 * np.arange(2000))
    print(f"tone at fs/20, phase says              {phase_delay(hardware(tone)[1000:], tone[1000:], 0.05):6.1f} clocks")
    print(f"expected: {pipeline} registers + group delay (65 - 1) / 2 = {(65 - 1) // 2}, so {pipeline + 32}")


if __name__ == "__main__":
    main()
