# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""fx: bit-true fixed-point arithmetic for the F4 models, on top of NumPy.

A fixed-point number here is a plain integer plus a format you keep in your
head (or in a comment): Q1.15 means 16 bits, 15 of them after the point, so the
integer 16384 stands for 16384 / 2**15 = 0.5. The functions work on integers
and on NumPy int64 arrays, so anything up to 63 bits is exact.

    to_fix(x, width, frac)        real to integer: round, then saturate
    to_real(n, frac)              integer back to real
    rshift(n, bits, mode)         drop bits: "trunc", "half_up" or "half_even"
    saturate(n, width)            clamp to the ends of a signed width-bit range
    wrap(n, width)                keep the low bits, as an adder that overflows does
    sqnr_db(x, y)                 signal over error, in dB
    ideal_snr_db(bits)            6.02 * bits + 1.76, for a full-scale sine
    spectrum_dbfs(x, full_scale)  windowed FFT, 0 dB at a full-scale tone

F8 builds on the same idea with your own golden models.
"""
from __future__ import annotations

import numpy as np

MODES = ("trunc", "half_up", "half_even")


def limits(width: int) -> tuple[int, int]:
    """Smallest and largest value of a signed width-bit integer."""
    return -(1 << (width - 1)), (1 << (width - 1)) - 1


def saturate(n, width: int):
    """Clamp to the signed range. What a good DSP block does with a result that is too big."""
    lo, hi = limits(width)
    return np.clip(n, lo, hi)


def wrap(n, width: int):
    """Keep the low `width` bits and read them as signed. What a plain adder does."""
    half = 1 << (width - 1)
    return ((np.asarray(n, dtype=np.int64) + half) & ((1 << width) - 1)) - half


def rshift(n, bits: int, mode: str = "half_even"):
    """Divide by 2**bits and drop the fraction, the way the hardware does.

    trunc      cut the bits off: always rounds toward minus infinity
    half_up    add half of an output step, then cut
    half_even  like half_up, but an exact half goes to the even neighbour
    """
    n = np.asarray(n, dtype=np.int64)
    if bits == 0:
        return n
    if mode == "trunc":
        return n >> bits
    half = 1 << (bits - 1)
    up = (n + half) >> bits
    if mode == "half_up":
        return up
    if mode == "half_even":
        tie = (n & ((1 << bits) - 1)) == half
        return np.where(tie, up & ~1, up)
    raise ValueError(f"mode must be one of {MODES}")


def to_fix(x, width: int, frac: int, mode: str = "half_even"):
    """Real number(s) to a signed width-bit integer with `frac` fraction bits, saturated."""
    scaled = np.asarray(x, dtype=np.float64) * 2.0**frac
    if mode == "trunc":
        n = np.floor(scaled)
    elif mode == "half_up":
        n = np.floor(scaled + 0.5)
    elif mode == "half_even":
        n = np.rint(scaled)
    else:
        raise ValueError(f"mode must be one of {MODES}")
    return saturate(n, width).astype(np.int64)


def to_real(n, frac: int):
    return np.asarray(n, dtype=np.float64) / 2.0**frac


def sqnr_db(x, y) -> float:
    """Power of the reference x over the power of the error y - x, in dB. Mean error counts too."""
    x = np.asarray(x)
    e = np.asarray(y) - x
    return float(10 * np.log10(np.mean(np.abs(x) ** 2) / np.mean(np.abs(e) ** 2)))


def ideal_snr_db(bits: float) -> float:
    """SNR of an ideal quantizer with a full-scale sine: 20 log10(2) * bits + 10 log10(1.5)."""
    return float(20 * np.log10(2) * bits + 10 * np.log10(1.5))


def spectrum_dbfs(x, full_scale: float, window: str = "hann"):
    """(frequency in cycles per sample, level in dB) of a real or complex record.

    0 dB is a tone that just reaches full scale: a real sine of amplitude
    full_scale for real input, a complex tone of that amplitude for complex input.
    Real input returns only the bins from 0 up to fs/2.
    """
    from scipy.signal import get_window

    x = np.asarray(x)
    n = len(x)
    w = get_window(window, n, fftbins=True)
    scale = full_scale * np.sum(w)
    if np.iscomplexobj(x):
        mag = np.abs(np.fft.fftshift(np.fft.fft(x * w))) / scale
        f = np.fft.fftshift(np.fft.fftfreq(n))
    else:
        mag = np.abs(np.fft.rfft(x * w)) * 2 / scale
        mag[0] /= 2  # DC has no mirror bin to share its power with
        f = np.fft.rfftfreq(n)
    return f, 20 * np.log10(np.maximum(mag, 1e-15))
