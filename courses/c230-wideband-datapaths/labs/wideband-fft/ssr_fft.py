#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""An N-point FFT that takes L samples per clock, built from L small FFTs, and an averaging spectrometer.

    python3 ssr_fft.py                     where every bin comes out, for N = 32 and L = 4
    python3 ssr_fft.py --watch 20          average for 20 ms and look for a tone 13 dB under the noise in its bin
    python3 ssr_fft.py --watch 20 --duty 0.05      the same 20 ms of wall clock, but captured in bursts

Simulated data. 230 module 3.
"""
from __future__ import annotations

import argparse

import numpy as np


def wideband_fft(x: np.ndarray, lanes: int) -> np.ndarray:
    """One frame of N samples. Returns an array [clock][lane], in the order the hardware gives the bins.

    Lane l holds samples n L + l. Each lane has its own M-point FFT (M = N / L). Then, at every clock,
    the L values of one bin are turned by a twiddle and combined by an L-point FFT across the lanes.
    """
    n = len(x)
    m = n // lanes
    per_lane = np.fft.fft(x.reshape(m, lanes), axis=0)                       # L streaming FFTs, side by side
    k, l = np.arange(m)[:, None], np.arange(lanes)[None, :]
    turned = per_lane * np.exp(-2j * np.pi * k * l / n)                      # L - 1 rotators
    return np.fft.fft(turned, axis=1)                                        # one small FFT across the lanes


def output_order(n: int, lanes: int) -> np.ndarray:
    """Which bin is on [clock][lane] of wideband_fft: bin k + q M on lane q at clock k."""
    m = n // lanes
    return np.arange(m)[:, None] + m * np.arange(lanes)[None, :]


def spectrometer(seconds: float, duty: float, n: int = 4096, fs: float = 2457.6e6, tone_snr_db: float = -13.0,
                 seed: int = 2) -> tuple[np.ndarray, float, int]:
    """Average power spectra for `seconds` of wall clock, using a fraction `duty` of the samples.

    The tone sits on bin 1000, `tone_snr_db` under the noise in its own bin. The average of K exponentially
    distributed bin powers is a gamma variable, so it is drawn directly instead of making K spectra.
    Returns the spectrum relative to the mean noise, its scatter, and K.
    """
    k = max(int(seconds * duty * fs / n), 1)
    rng = np.random.default_rng(seed)
    noise = rng.gamma(k, 1 / k, n)
    noise[1000] += 10 ** (tone_snr_db / 10)
    return noise, 1 / np.sqrt(k), k


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--watch", type=float, metavar="MS")
    ap.add_argument("--duty", type=float, default=1.0)
    a = ap.parse_args()
    if a.watch is None:
        n, lanes = 32, 4
        x = np.random.default_rng(0).normal(size=n) + 0j
        got, where = wideband_fft(x, lanes), output_order(n, lanes)
        print(f"N = {n}, {lanes} lanes: {lanes} FFTs of {n // lanes} points, then one of {lanes} across")
        print("clock   lane 0  lane 1  lane 2  lane 3")
        for t, row in enumerate(where):
            print(f"{t:5d}   " + "  ".join(f"bin {b:2d}" for b in row))
        print(f"largest difference from np.fft.fft: {np.abs(got - np.fft.fft(x)[where]).max():.1e}")
        return
    s, scatter, k = spectrometer(a.watch / 1e3, a.duty)
    print(f"{k} spectra of 4096 points averaged; the noise scatters by {scatter:.3%} ({10 * np.log10(1 + scatter):.3f} dB)")
    z = (s[1000] - np.delete(s, 1000).mean()) / np.delete(s, 1000).std()
    print(f"the tone at bin 1000 stands {z:.1f} standard deviations above the floor ({10**-1.3 / scatter:.1f} expected)")


if __name__ == "__main__":
    main()
