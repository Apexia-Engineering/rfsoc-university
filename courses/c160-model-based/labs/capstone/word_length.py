#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""What does an FFT's word length do to the noise floor, and what does it cost in DSP slices?

Every stage here halves its result, so the output is the spectrum divided by N.

The FFT here is the golden model's (radix 2, halved and rounded at every stage) with the word
length and the twiddle length as parameters. It is not the FFT in DSP HDL Toolbox, which splits
its stages differently, but it rounds as often and as far, so its noise is a fair guide.

    python3 word_length.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "capstone/model"))
import spectrum_model as sm  # noqa: E402

N = sm.NFFT


def fft_words(x: np.ndarray, data_bits: int, tw_bits: int) -> np.ndarray:
    """Frames of complex numbers (|x| <= 1 at the input) through a fixed-point FFT with two integer
    bits in data and twiddles, returned as real numbers. Output order is natural."""
    df, tf = data_bits - 2, tw_bits - 2
    re, im = (np.rint(v * 2.0**df).astype(np.int64) for v in (x.real, x.imag))
    block = x.shape[-1]
    lead = x.shape[:-1]
    while block >= 2:
        half = block // 2
        re, im = re.reshape(*lead, -1, block), im.reshape(*lead, -1, block)
        ar, ai, br, bi = re[..., :half], im[..., :half], re[..., half:], im[..., half:]
        ang = 2 * np.pi * np.arange(half) / block
        wr, wi = (np.rint(2.0**tf * v).astype(np.int64) for v in (np.cos(ang), -np.sin(ang)))
        dr, di = ar - br, ai - bi
        re = np.concatenate([sm.round_even_shift(ar + br, 1), sm.round_even_shift(dr * wr - di * wi, 1 + tf)], -1)
        im = np.concatenate([sm.round_even_shift(ai + bi, 1), sm.round_even_shift(dr * wi + di * wr, 1 + tf)], -1)
        block = half
    order = sm.bit_reverse(x.shape[-1])
    return (re.reshape(*lead, -1)[..., order] + 1j * im.reshape(*lead, -1)[..., order]) / 2.0**df


def windowed(frames: int = 16, noise_dbfs: float | None = -69.0) -> np.ndarray:
    """A tone at -12 dBFS and the capstone's simulated noise, after an exact Hann window."""
    i, q = sm.simulate([(1300.0, 0.25)], N * frames, noise_dbfs=noise_dbfs)
    return ((i + 1j * q) / 2**15).reshape(frames, N) * (sm.hann() / 2**16)


def away_from_tone() -> np.ndarray:
    keep = np.ones(N, bool)
    keep[(np.arange(-8, 9) + sm.mhz_to_bin(1300.0)) % N] = False
    return keep


def floor_and_zeros(y: np.ndarray) -> tuple[float, float]:
    """Mean level of the bins away from the tone, in dBFS, and the share that is exactly zero."""
    quiet = y[:, away_from_tone()]
    return (float(10 * np.log10(np.mean(np.abs(quiet) ** 2) / sm.coherent_gain() ** 2)),
            float(np.mean(quiet == 0)))


def dsps_per_multiplier(data_bits: int, tw_bits: int) -> int:
    """A DSP48E2 multiplies 27 by 18 bits. Two cover a product that is too wide on one side only."""
    a, b = max(data_bits, tw_bits), min(data_bits, tw_bits)
    return 1 if a <= 27 and b <= 18 else 2 if b <= 27 else 4


def main() -> int:
    x = windowed()
    true_floor, _ = floor_and_zeros(np.fft.fft(x) / N)
    print(f"noise floor of the samples themselves: {true_floor:.1f} dBFS per bin\n")
    print(f"{'data bits':>9}{'twiddle bits':>14}{'floor reads':>14}{'bins at zero':>14}{'DSP48E2, 20 products':>22}")
    for data, tw in ((16, 16), (18, 18), (20, 20), (24, 18), (24, 24)):
        floor, zeros = floor_and_zeros(fft_words(x, data, tw))
        # A 4096-point radix-2^2 FFT has five complex multipliers of four products each.
        print(f"{data:>9}{tw:>14}{floor:>14.1f}{zeros:>14.1%}{20 * dsps_per_multiplier(data, tw):>22}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
