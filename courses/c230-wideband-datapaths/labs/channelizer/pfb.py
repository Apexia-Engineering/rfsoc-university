#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Polyphase channelizer: the slow way, the fast way, and the integer model the RTL must match.

    python3 pfb.py                        a tone in the middle of channel 3
    python3 pfb.py --tone 3.5             halfway between channels 3 and 4
    python3 pfb.py --tone 3 --no-scaling  the FFT without its divide-by-two at every stage
    python3 pfb.py --tone 3.2 --dbfs 6    a tone 6 dB too strong for 16 bits, so it clips before the filter bank
    python3 pfb.py --isolation            sweep a tone through every frequency and report the worst leak
    python3 pfb.py --write-mem            rebuild mem/coefs.mem and mem/twiddles.mem

Tones are given in channels: 3.0 is the centre of channel 3. Simulated data. 230 module 2.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
M = 16                         # channels, and samples per clock in the RTL
T = 8                          # taps per branch
W = 18                         # bits inside the filter bank and the FFT


# ------------------------------------------------------------------ floating point
def prototype(m: int = M, t: int = T, beta: float = 7.0, cutoff: float = 1.0) -> np.ndarray:
    """Windowed sinc, M T taps, 6 dB down at the channel edge. Sums to M, so a centred tone keeps its level."""
    n = np.arange(m * t) - (m * t - 1) / 2
    h = np.sinc(cutoff * n / m) * np.kaiser(m * t, beta)
    return h * m / h.sum()


def direct(x: np.ndarray, h: np.ndarray, m: int, hop: int | None = None) -> np.ndarray:
    """What a channelizer means: for each channel, mix down, filter, keep one sample in `hop`."""
    hop = hop or m
    n = np.arange(len(x))
    frames = (len(x) - len(h)) // hop + 1
    out = np.empty((frames, m), dtype=complex)
    for k in range(m):
        y = np.convolve(x * np.exp(-2j * np.pi * k * n / m), h[::-1], mode="valid")
        out[:, k] = y[::hop][:frames] / m
    return out


def polyphase(x: np.ndarray, h: np.ndarray, m: int, hop: int | None = None) -> np.ndarray:
    """The same numbers from one filter's work and one FFT a frame: weight, fold, transform."""
    hop = hop or m
    frames = (len(x) - len(h)) // hop + 1
    out = np.empty((frames, m), dtype=complex)
    for f in range(frames):
        v = (x[f * hop: f * hop + len(h)] * h).reshape(-1, m).sum(axis=0)     # T taps in each of M branches
        out[f] = np.fft.fft(np.roll(v, f * hop % m)) / m                       # no roll when hop is m
    return out


def channel_response(h: np.ndarray, m: int, offset: np.ndarray) -> np.ndarray:
    """Level in dB of a tone `offset` channels away from the channel's centre."""
    n = np.arange(len(h))
    return 20 * np.log10(np.abs(np.exp(-2j * np.pi * np.outer(np.atleast_1d(offset), n) / m) @ h) / m + 1e-15)


# ------------------------------------------------------------------ integers, as the RTL does it
def quantized_prototype() -> np.ndarray:
    """Q1.15 coefficients. Each branch sums to about 1.0."""
    return np.round(prototype() * 32768).astype(np.int64)


def twiddles() -> tuple[np.ndarray, np.ndarray]:
    a = 2 * np.pi * np.arange(M // 2) / M
    return tuple(np.minimum(np.round(32768 * v), 32767).astype(np.int64) for v in (np.cos(a), -np.sin(a)))


def round_shift(v, bits: int):
    v = np.asarray(v, dtype=np.int64)
    return v if bits == 0 else (v + (1 << (bits - 1))) >> bits


def sat(v, bits: int):
    return np.clip(v, -(1 << (bits - 1)), (1 << (bits - 1)) - 1)


def wrap(v, bits: int):
    half = 1 << (bits - 1)
    return ((np.asarray(v, dtype=np.int64) + half) & ((1 << bits) - 1)) - half


def fixed_fir(xi: np.ndarray, xq: np.ndarray, h: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """One row per frame, one column per branch, W bits. The delay line starts at zero, as after a reset."""
    def one(x):
        rows = np.concatenate([np.zeros((T - 1, M), np.int64), x.reshape(-1, M)])
        taps = h.reshape(T, M)
        s = sum(rows[r: len(rows) - (T - 1) + r] * taps[r] for r in range(T))
        return sat(round_shift(s, 15), W)
    return one(xi), one(xq)


def fixed_fft(vi: np.ndarray, vq: np.ndarray, scaling: bool = True) -> tuple[np.ndarray, np.ndarray]:
    """Radix-2, decimation in frequency. Each stage halves, or, without scaling, wraps when it overflows."""
    i, q = vi.copy(), vq.copy()
    cr, ci = twiddles()
    size, stride = M, 1
    while size > 1:
        half = size // 2
        for start in range(0, M, size):
            a, b = slice(start, start + half), slice(start + half, start + size)
            tr, ti = cr[:: stride][:half], ci[:: stride][:half]
            si, sq, di, dq = i[:, a] + i[:, b], q[:, a] + q[:, b], i[:, a] - i[:, b], q[:, a] - q[:, b]
            k = 1 if scaling else 0
            pi, pq = di * tr - dq * ti, di * ti + dq * tr
            fit = sat if scaling else wrap
            i[:, a], q[:, a] = fit(round_shift(si, k), W), fit(round_shift(sq, k), W)
            i[:, b], q[:, b] = fit(round_shift(pi, 15 + k), W), fit(round_shift(pq, 15 + k), W)
        size, stride = half, stride * 2
    order = [int(f"{k:0{M.bit_length() - 1}b}"[::-1], 2) for k in range(M)]     # undo the bit reversal
    return i[:, order], q[:, order]


def channelize(xi: np.ndarray, xq: np.ndarray, scaling: bool = True) -> tuple[np.ndarray, np.ndarray]:
    """16-bit samples in, 16-bit channels out, one row per clock."""
    i, q = fixed_fft(*fixed_fir(xi, xq, quantized_prototype()), scaling)
    fit = sat if scaling else wrap
    return fit(i, 16), fit(q, 16)


# ------------------------------------------------------------------ measurements
def tone(channel: float, frames: int, dbfs: float = -1.0) -> tuple[np.ndarray, np.ndarray]:
    z = 32767 * 10 ** (dbfs / 20) * np.exp(2j * np.pi * channel / M * np.arange(frames * M))
    return tuple(sat(v.round().astype(np.int64), 16) for v in (z.real, z.imag))


def levels(channel: float, scaling: bool = True, frames: int = 256, dbfs: float = -1.0) -> np.ndarray:
    """RMS level of each channel in dBFS, once the filter has filled."""
    i, q = channelize(*tone(channel, frames, dbfs), scaling)
    p = (i[T:].astype(float) ** 2 + q[T:].astype(float) ** 2).mean(axis=0) / 32767**2
    return 10 * np.log10(p + 1e-12)


def isolation(step: float = 1 / 16, scaling: bool = True) -> tuple[float, float, np.ndarray, np.ndarray]:
    """Sweep a tone over the band. Returns the worst level, relative to the tone, two or more channels away,
    its position, and the whole sweep as (position, worst leak)."""
    at = np.arange(0, M, step)
    worst = np.empty(len(at))
    for n, c in enumerate(at):
        lv = levels(c, scaling, frames=64)
        away = np.abs((np.arange(M) - c + M / 2) % M - M / 2)
        worst[n] = lv[away >= 1.5].max() + 1.0                 # the tone is at -1 dBFS
    return worst.max(), at[int(np.argmax(worst))], at, worst


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tone", type=float, default=3.0)
    ap.add_argument("--dbfs", type=float, default=-1.0)
    ap.add_argument("--no-scaling", action="store_true")
    ap.add_argument("--isolation", action="store_true")
    ap.add_argument("--write-mem", action="store_true")
    a = ap.parse_args()
    if a.write_mem:
        (HERE / "mem").mkdir(exist_ok=True)
        cr, ci = twiddles()
        (HERE / "mem/coefs.mem").write_text("".join(f"{int(v) & 0xFFFF:04x}\n" for v in quantized_prototype()))
        (HERE / "mem/twiddles.mem").write_text("".join(f"{int(s) & 0xFFFF:04x}{int(c) & 0xFFFF:04x}\n" for c, s in zip(cr, ci)))
        print("wrote mem/coefs.mem and mem/twiddles.mem")
        return
    if a.isolation:
        worst, at, _, _ = isolation()
        print(f"{M} channels, {T} taps a branch: the worst leak is {worst:.1f} dB, with the tone at channel {at:.2f}")
        return
    print(f"tone at channel {a.tone:g}, {a.dbfs:+.1f} dBFS" + (", FFT stages not scaled" if a.no_scaling else ""))
    for k, v in enumerate(levels(a.tone, not a.no_scaling, dbfs=a.dbfs)):
        print(f"  channel {k:2d}  {v:7.1f} dBFS  {'#' * max(0, round((v + 100) / 4))}")


if __name__ == "__main__":
    main()
