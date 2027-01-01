#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""What a DAC really outputs, as in F5 module 7.

    python3 dac.py 1800                  the tone and its images, 0 to 10 GHz, normal (NRZ) output
    python3 dac.py 1415.2 --mode mix     the same samples through a mix-mode output
    python3 dac.py 1800 --inverse-sinc   with the RF-DAC's inverse sinc filter in front

The waveform is built the way the DAC makes it, as steps that last one sample period, and then
measured with an FFT. The prediction next to it is the closed formula. Frequencies in MHz.
Levels are relative to what the same samples would give with no roll-off at all. Needs NumPy.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))    # labs/, for rfs.py
import rfs  # noqa: E402

FINE = 64                   # points drawn inside each sample period
# The Gen 3 RF-DAC's first-zone inverse sinc filter: 11 taps, from AMD PG269, over 512.
INVERSE_SINC = np.array([-1, 3, -6, 15, -52, 594, -52, 15, -6, 3, -1]) / 512


def nrz_db(f: float, fs: float = rfs.FS) -> float:
    """Level of an output line at f when each sample is held for a whole period: |sin x / x|."""
    return float(20 * np.log10(max(abs(np.sinc(f / fs)), 1e-15)))


def mix_db(f: float, fs: float = rfs.FS) -> float:
    """The same for mix mode, where the second half of each period is inverted: |sin^2 x / x|."""
    x = np.pi * f / (2 * fs)
    return float(20 * np.log10(max(abs(np.sin(x) ** 2 / x), 1e-15))) if f else -300.0


def inverse_sinc_db(f: float, fs: float = rfs.FS) -> float:
    """Gain of the inverse sinc filter at f."""
    k = np.arange(-5, 6)
    return float(20 * np.log10(abs(np.sum(INVERSE_SINC * np.exp(-2j * np.pi * f / fs * k)))))


def output_lines(f: float, fs: float = rfs.FS, upto: float = 10000.0) -> list[float]:
    """Every frequency below `upto` at which a DAC tone at f comes out: k fs - f and k fs + f."""
    out = {f}
    k = 1
    while k * fs - f < upto:
        out |= {k * fs - f, k * fs + f}
        k += 1
    return sorted(x for x in out if x < upto)


def waveform(samples: np.ndarray, mode: str = "nrz") -> np.ndarray:
    """The output voltage between samples: a step per sample, or a step and its negative."""
    pulse = np.ones(FINE)
    if mode == "mix":
        pulse[FINE // 2:] = -1
    return (samples[:, None] * pulse).ravel()


def simulate(f: float, mode: str = "nrz", fs: float = rfs.FS, n: int = 12288,
             inverse_sinc: bool = False) -> dict[float, float]:
    """Measured level in dB of the tone and each of its images, for full-scale samples at f."""
    f = round(f * n / fs) * fs / n              # a whole number of cycles: 0.4 MHz steps at 4915.2
    x = np.cos(2 * np.pi * f / fs * np.arange(n) + 0.3)
    if inverse_sinc:                            # periodic, because the tone is
        x = np.real(np.fft.ifft(np.fft.fft(x) * np.fft.fft(np.roll(np.pad(INVERSE_SINC, (0, n - 11)), -5))))
    y = waveform(x, mode)
    spec = np.abs(np.fft.rfft(y)) / (len(y) / 2)
    df = fs / n
    return {line: float(20 * np.log10(max(spec[int(round(line / df))], 1e-15))) for line in output_lines(f, fs)}


def table(f: float, mode: str, fs: float = rfs.FS, inverse_sinc: bool = False) -> str:
    formula = mix_db if mode == "mix" else nrz_db
    got = simulate(f, mode, fs, inverse_sinc=inverse_sinc)
    f = min(got)
    boost = inverse_sinc_db(f, fs) if inverse_sinc else 0.0
    out = [f"{f:.1f} MHz samples at {fs:.1f} MSPS, {'mix mode' if mode == 'mix' else 'NRZ'}"
           + (f", inverse sinc adding {boost:.2f} dB" if inverse_sinc else ""),
           "       MHz   zone   formula   drawn and measured"]
    for line, level in got.items():
        out.append(f"  {line:8.1f}   {rfs.zone(line, fs):4d}   {formula(line, fs) + boost:6.2f}    {level:6.2f} dB")
    if inverse_sinc:
        out.append(f"largest full-scale tone at this frequency without clipping: {-boost:.2f} dBFS")
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("freq", type=float, help="the tone in the samples, MHz, below half the sample rate")
    ap.add_argument("--mode", choices=["nrz", "mix"], default="nrz")
    ap.add_argument("--fs", type=float, default=rfs.FS)
    ap.add_argument("--inverse-sinc", action="store_true")
    args = ap.parse_args(argv)
    if not 0 < args.freq < args.fs / 2:
        ap.error("the samples can only hold frequencies between 0 and fs/2")
    print(table(args.freq, args.mode, args.fs, args.inverse_sinc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
