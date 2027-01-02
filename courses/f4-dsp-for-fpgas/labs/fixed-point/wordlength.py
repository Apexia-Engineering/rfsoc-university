#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F4 module 1: what a word length, a rounding mode and an overflow do to a sine.

    python3 wordlength.py            every table
    python3 wordlength.py --snr      signal-to-noise ratio against word length
    python3 wordlength.py --bias     the offset each rounding mode leaves behind
    python3 wordlength.py --clip     wrapping against saturating, a little past full scale
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import fx  # noqa: E402

N = 65536
CYCLES = 4099  # odd and prime, so every sample of the record has a different phase


def sine(amplitude: float = 1.0) -> np.ndarray:
    return amplitude * np.sin(2 * np.pi * CYCLES * np.arange(N) / N + 0.1)


def snr_table() -> list[tuple[int, float, float, float]]:
    """(bits, 6.02 N + 1.76, measured at full scale, measured 20 dB down)."""
    rows = []
    for bits in (8, 10, 12, 14, 16):
        frac = bits - 1
        top = 1 - 2.0**-frac  # largest value the format holds, so nothing clips
        got = []
        for level in (top, top * 10 ** (-20 / 20)):
            x = sine(level)
            got.append(fx.sqnr_db(x, fx.to_real(fx.to_fix(x, bits, frac), frac)))
        rows.append((bits, fx.ideal_snr_db(bits), got[0], got[1]))
    return rows


def bias_table(in_bits: int = 20, out_bits: int = 16) -> list[tuple[str, float, float, float]]:
    """(mode, mean error in output LSB, that offset in dBFS, SNR) when 20-bit data drops to 16."""
    drop = in_bits - out_bits
    x = fx.to_fix(sine(0.9), in_bits, in_bits - 1)
    rows = []
    for mode in fx.MODES:
        y = fx.saturate(fx.rshift(x, drop, mode), out_bits)
        err = y - x / 2**drop
        mean = float(np.mean(err))
        dbfs = 20 * np.log10(abs(mean) / 2 ** (out_bits - 1)) if abs(mean) > 1e-6 else -np.inf
        rows.append((mode, mean, dbfs, fx.sqnr_db(x / 2**drop, y)))
    return rows


def clip_table(bits: int = 12) -> list[tuple[float, float, float]]:
    """(peak level in dBFS, SNR if the adder wraps, SNR if it saturates)."""
    frac = bits - 1
    rows = []
    for db in (-0.1, 0.1, 0.5, 1.0, 3.0):
        x = sine(10 ** (db / 20))
        n = np.rint(x * 2**frac).astype(np.int64)
        rows.append((db, fx.sqnr_db(x, fx.to_real(fx.wrap(n, bits), frac)), fx.sqnr_db(x, fx.to_real(fx.saturate(n, bits), frac))))
    return rows


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("snr", "bias", "clip"):
        ap.add_argument(f"--{name}", action="store_true")
    args = ap.parse_args()
    every = not (args.snr or args.bias or args.clip)
    if args.snr or every:
        print("bits  6.02N+1.76  full scale  20 dB down")
        for b, ideal, full, low in snr_table():
            print(f"{b:4d}  {ideal:10.2f}  {full:10.2f}  {low:10.2f}")
    if args.bias or every:
        print("\nmode       mean error    as a DC line     SNR")
        for mode, mean, dbfs, snr in bias_table():
            line = f"{dbfs:8.1f} dBFS" if np.isfinite(dbfs) else "         none"
            print(f"{mode:9s}  {abs(mean) if abs(mean) < 1e-6 else mean:+.4f} LSB  {line}  {snr:6.2f} dB")
    if args.clip or every:
        print("\npeak       wraps   saturates   (12 bits, SNR in dB)")
        for db, w, s in clip_table():
            print(f"{db:+.1f} dBFS  {w:5.1f}  {s:10.1f}")


if __name__ == "__main__":
    main()
