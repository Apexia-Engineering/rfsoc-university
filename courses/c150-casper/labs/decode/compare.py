#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""One signal, two instruments: the spectrum from the BRAMs, and one that Python makes from a snapshot.

    python3 compare.py

Python uses the same filter bank in floating point. Both levels are in dBFS: a complex sine that fills
the 16-bit samples is 0. If the two agree, your decoding, your scaling and the FPGA's arithmetic agree.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE / "solution"), str(HERE.parent / "casper-dsp")]
import decode  # noqa: E402
from casper_dsp import pfb_coeffs  # noqa: E402
from mistakes import running_board, snapshots  # noqa: E402

N, TAPS, GAIN = 2048, 4, 1.0039                      # GAIN: what the filter does to a tone in a channel's centre


def from_memories(fpga) -> np.ndarray:
    """The accumulator has 34 fraction bits, and the filter bank halves the amplitude."""
    _, total = decode.spectrum(fpga)
    return total / fpga.read_uint("acc_len") * 2.0**-34 / (GAIN / 2) ** 2


def from_samples(x: np.ndarray) -> tuple[np.ndarray, int]:
    frames, c = x.reshape(-1, N), pfb_coeffs(11, TAPS).reshape(TAPS, N)
    count = len(frames) - TAPS + 1
    folded = sum(c[t] * frames[t:t + count] for t in range(TAPS))
    return (np.abs(np.fft.fft(folded, axis=1) / N / GAIN) ** 2).mean(axis=0), count


def describe(power: np.ndarray) -> tuple[int, float, float, float]:
    """Strongest channel, its level, mean and scatter of the floor. Skips the tone and its neighbours."""
    k, level = int(power.argmax()), 10 * np.log10(power)
    quiet = np.abs(np.arange(N) - k) > 8
    return k, float(level[k]), float(10 * np.log10(power[quiet].mean())), float(level[quiet].std())


if __name__ == "__main__":
    board, fpga = running_board()
    python, count = from_samples(decode.iq(*snapshots(board, fpga, together=True)))
    print("                     channel     tone     floor   scatter   spectra")
    for name, power, spectra in (("q1 to q8", from_memories(fpga), fpga.read_uint("acc_len")), ("Python, 1 snapshot", python, count)):
        k, tone, floor, scatter = describe(power)
        print(f"{name:20s} {k:6d}  {tone:8.2f}  {floor:8.2f}  {scatter:7.3f}   {spectra:7d}")
