# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Try a set of word lengths on real-looking data before you write any hardware.

    python3 fixed.py ranges     how big every value in the filter gets, and the worst case
    python3 fixed.py sweep      error against word length
    python3 fixed.py errors     what rounding, truncation and overflow errors look like
    python3 fixed.py level      error against input level
"""
from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass, replace
from math import ceil, log2
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "golden-model"))
from fir_float import design, fir_float  # noqa: E402

X_FRAC = 15


@dataclass(frozen=True)
class Formats:
    h_bits: int = 16      # bits in each tap, sign included
    h_frac: int = 17      # how many of them are after the binary point
    acc_bits: int = 34    # the sum of products
    y_bits: int = 16      # the output
    y_frac: int = 15
    rounding: str = "nearest"     # or "floor": just drop the low bits
    overflow: str = "saturate"    # or "wrap"


def scene(name: str, n: int = 20000, seed: int = 3) -> np.ndarray:
    """Synthetic input, 16-bit: wideband noise in the passband plus a tone outside it.

    quiet   about -50 dBFS rms, a weak signal
    normal  about -20 dBFS rms, what a level control aims for
    loud    peaks clipped at full scale, a strong signal that just arrived
    """
    rng = np.random.default_rng(seed)
    t = np.arange(n)
    noise = np.convolve(rng.standard_normal(n + 200), np.sinc(0.14 * np.arange(-100, 101)) * 0.14 * np.hamming(201))[200 : n + 200]
    x = noise / noise.std() + 0.5 * np.sin(2 * np.pi * 0.31 * t)
    rms = {"quiet": 0.0032, "normal": 0.1, "loud": 0.9}[name]
    return quantize_input(rms * x / x.std())


def quantize_input(x: np.ndarray) -> np.ndarray:
    return np.clip(np.floor(x * 2**X_FRAC + 0.5), -(2**15), 2**15 - 1).astype(np.int64)


def wrap(v: np.ndarray, bits: int) -> np.ndarray:
    return ((v + (1 << (bits - 1))) & ((1 << bits) - 1)) - (1 << (bits - 1))


def fir_fixed(x: np.ndarray, f: Formats) -> np.ndarray:
    """The filter with these formats, in integers. Returns the output as real values."""
    lim = 1 << (f.h_bits - 1)
    h = np.floor(design() * 2.0**f.h_frac + 0.5).astype(np.int64)
    if h.max() > lim - 1 or h.min() < -lim:
        raise ValueError(f"the largest tap, {design().max():.3f}, does not fit {f.h_bits} bits with {f.h_frac} after the point")
    acc = wrap(np.convolve(x, h)[: len(x)], f.acc_bits)
    shift = X_FRAC + f.h_frac - f.y_frac
    half = (1 << (shift - 1)) if f.rounding == "nearest" and shift > 0 else 0
    y = (acc + half) >> shift if shift >= 0 else acc << -shift
    top = 1 << (f.y_bits - 1)
    y = np.clip(y, -top, top - 1) if f.overflow == "saturate" else wrap(y, f.y_bits)
    return y / 2.0**f.y_frac


def reference(x: np.ndarray) -> np.ndarray:
    """The same input through the float filter."""
    return fir_float(x / 2.0**X_FRAC)


def snr_db(x: np.ndarray, f: Formats) -> float:
    ref = reference(x)
    err = fir_fixed(x, f) - ref
    return 10 * np.log10(np.mean(ref**2) / np.mean(err**2))


def worst_case_bits(h: np.ndarray, x_bits: int = 16) -> int:
    """Signed bits that hold sum(|h|) times the most negative input."""
    return ceil(log2(float(np.abs(h).sum()) * 2 ** (x_bits - 1))) + 1


def stopband_db(f: Formats) -> float:
    """The highest point of the filter's response above 0.18 of the sample rate."""
    h = np.floor(design() * 2.0**f.h_frac + 0.5) / 2.0**f.h_frac
    w = np.linspace(0.18, 0.5, 2000)
    H = np.abs(np.exp(-2j * np.pi * np.outer(w, np.arange(len(h)))) @ h)
    return 20 * np.log10(H.max())


def signed_bits(lo: int, hi: int) -> int:
    """The fewest signed bits that hold both ends."""
    return max((int(hi)).bit_length(), (-int(lo) - 1).bit_length() if lo < 0 else 0) + 1


def ranges() -> None:
    h = np.floor(design() * 2.0**17 + 0.5).astype(np.int64)
    print(f"{'':20}{'smallest':>14}{'largest':>14}{'bits seen':>11}")
    for name in ("quiet", "normal", "loud"):
        x = scene(name)
        acc = np.convolve(x, h)[: len(x)]
        for what, v in (("input", x), ("sum of products", acc)):
            print(f"{name:7}{what:13}".ljust(20) + f"{v.min():14d}{v.max():14d}{signed_bits(v.min(), v.max()):11d}")
    print(f"worst case for the sum: {int(np.abs(h).sum()) * 2**15}, which needs {worst_case_bits(h)} bits")


def sweep() -> None:
    x = scene("normal")
    base = Formats()
    print("taps  SNR (dB)  highest stopband (dB)      output  SNR (dB)")
    for b in range(8, 21, 2):
        tap = replace(base, h_bits=b, h_frac=b + 1, y_bits=24, y_frac=23, acc_bits=48)
        out = replace(base, h_bits=25, h_frac=26, y_bits=b, y_frac=b - 1, acc_bits=48)
        print(f"{b:4d}  {snr_db(x, tap):8.1f}  {stopband_db(tap):21.1f}      {b:6d}  {snr_db(x, out):8.1f}")


CASES = {
    "rounded": Formats(),
    "truncated": Formats(rounding="floor"),
    "12-bit output": Formats(y_bits=12, y_frac=11),
    "32-bit sum": Formats(acc_bits=32),
    "output wraps": Formats(overflow="wrap"),
}


def errors() -> None:
    for name in ("normal", "loud"):
        errors_on(name)


def errors_on(name: str) -> None:
    x = scene(name)
    ref = reference(x)
    clean = np.clip(ref, -1, 1 - 2.0**-15)               # what a 16-bit output could hold at best
    print(f"errors on the {name} scene, in output LSBs (one LSB is 2^-15)")
    print(f"{'':20}{'mean':>9}{'rms':>11}{'largest':>10}{'over 1 LSB':>12}")
    for label, f in CASES.items():
        e = (fir_fixed(x, f) - clean) * 2**15
        print(f"{label:20}{e.mean():9.3f}{np.sqrt(np.mean(e**2)):11.3f}{np.abs(e).max():10.1f}{np.mean(np.abs(e) > 1.0001) * 100:11.2f}%")


def level() -> None:
    print("input rms (dBFS)   " + "".join(f"{k:>20}" for k in CASES))
    for dbfs in range(-60, 1, 6):
        print(f"{dbfs:16d}   " + "".join(f"{level_snr(dbfs, f):20.1f}" for f in CASES.values()))


def level_snr(dbfs: float, f: Formats) -> float:
    x0 = scene("normal").astype(float)
    x = quantize_input(x0 / x0.std() * 10 ** (dbfs / 20))
    return snr_db(x, f)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["ranges", "sweep", "errors", "level"])
    {"ranges": ranges, "sweep": sweep, "errors": errors, "level": level}[ap.parse_args().what]()
