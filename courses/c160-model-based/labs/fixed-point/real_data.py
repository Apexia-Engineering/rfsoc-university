#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The same filter and the same types, fed three inputs that never go past 0.95 of full scale.

The filter is a 63-tap low-pass with a gain of 1. Its output type was picked after looking at
a tone sweep, which never gets past 1.0. Then the real data arrives.

    python3 real_data.py
"""
from __future__ import annotations

import numpy as np

from fxp import Fmt, fit, shift_round, to_fixed, to_real

X = Fmt(16, 15)
H = Fmt(16, 15)
Y = Fmt(16, 15)                                  # chosen from the tone sweep: one sign bit, no more
RATE = 307.2e6                                   # samples per second, to turn a count into a rate


def lowpass(taps: int = 63, cutoff: float = 0.5) -> np.ndarray:
    """A Hamming-windowed sinc, cutoff as a fraction of Nyquist, scaled to a gain of 1 at DC."""
    n = np.arange(taps) - (taps - 1) / 2
    h = cutoff * np.sinc(cutoff * n) * (0.54 + 0.46 * np.cos(2 * np.pi * n / (taps - 1)))
    return h / h.sum()


def filter_exact(x_int: np.ndarray, h_int: np.ndarray) -> np.ndarray:
    """Full-precision sum of products, X.frac + H.frac fraction bits."""
    return np.convolve(x_int, h_int)[:len(x_int)]


def signals(seed: int = 3) -> dict[str, np.ndarray]:
    rng = np.random.default_rng(seed)
    n = np.arange(4000)
    sweep = np.concatenate([0.95 * np.sin(2 * np.pi * f * n) for f in np.linspace(0.001, 0.499, 250)])
    noise = np.clip(rng.normal(0, 10 ** (-10 / 20), 2_000_000), -0.95, 0.95)
    data = np.repeat(rng.choice([-0.8, 0.8], 250_000), 4)
    return {
        "tone sweep, 250 frequencies, peak 0.95": sweep,
        "wideband noise, -10 dBFS, clipped at 0.95": noise,
        "square data, +0.8 or -0.8, 4 samples a bit": data,
    }


def run(x: np.ndarray, action: str) -> tuple[np.ndarray, int, float]:
    h_int, _ = to_fixed(lowpass(), H)
    x_int, _ = to_fixed(x, X)
    acc = filter_exact(x_int, h_int)
    y, over = fit(shift_round(acc, X.frac + H.frac - Y.frac, "Convergent"), Y, action)
    return y, over, float(np.max(np.abs(acc)) / 2.0 ** (X.frac + H.frac))


def main() -> int:
    h_int, _ = to_fixed(lowpass(), H)
    response = np.abs(np.fft.rfft(to_real(h_int, H), 65536))
    print(f"{len(h_int)} taps: largest gain for a tone {response.max():.4f}, "
          f"largest gain for anything {np.abs(to_real(h_int, H)).sum():.4f}\n")
    print(f"{'input':<45}{'peak out':>9}{'overflows':>11}{'per million':>13}")
    for name, x in signals().items():
        _, over, peak = run(x, "Wrap")
        print(f"{name:<45}{peak:>9.4f}{over:>11}{over / len(x) * 1e6:>13.1f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
