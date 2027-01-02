#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The tuner in NumPy, bit for bit: oscillator, mixer and filter, and the files for the test bench.

    python3 tuner_model.py --taps src/taps.h           design the filter and write its taps for C++
    python3 tuner_model.py --vectors build/vectors     in.txt and expected.txt for Vitis HLS

Formats: samples Q1.15, oscillator and baseband Q2.16, taps Q1.17. Frequencies in MHz.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np

FS = 307.2                      # complex samples per microsecond
TAPS, HALF = 33, 16
CUTOFF = 36.0                   # MHz, the -6 dB point of the low-pass filter
KAISER = 5.65                   # about 60 dB of stop band
PHASE_BITS = 12


def round_half_up(x: np.ndarray) -> np.ndarray:
    return np.floor(np.asarray(x) + 0.5).astype(np.int64)


def round_even_shift(v: np.ndarray, shift: int) -> np.ndarray:
    """v / 2**shift to the nearest integer, ties to even: what AP_RND_CONV does."""
    v = np.asarray(v, np.int64)
    down, rest, half = v >> shift, v & ((1 << shift) - 1), 1 << (shift - 1)
    return down + ((rest > half) | ((rest == half) & (down & 1 == 1)))


def clip(v: np.ndarray, bits: int = 18) -> np.ndarray:
    return np.clip(v, -(1 << (bits - 1)), (1 << (bits - 1)) - 1)


def taps() -> np.ndarray:
    """All 33 taps in Q1.17: a windowed sinc. Their sum is exactly 1, so a tone at 0 Hz keeps its level."""
    k = np.arange(TAPS) - HALF
    h = np.sinc(2 * CUTOFF / FS * k) * np.kaiser(TAPS, KAISER)
    t = round_half_up(h / h.sum() * 2**17)
    t[HALF] += 2**17 - t.sum()
    return t


def tuning_word(mhz: float) -> int:
    """The 32-bit step for an oscillator frequency. Negative frequencies wrap."""
    return int(np.round(mhz / FS * 2**32)) % 2**32


def nco(step: int, count: int, phase_bits: int = PHASE_BITS) -> tuple[np.ndarray, np.ndarray]:
    phase = (np.arange(count, dtype=np.uint64) * np.uint64(step)) & np.uint64(0xFFFFFFFF)
    a = (phase >> np.uint64(32 - phase_bits)).astype(np.int64)
    table = round_half_up(2**16 * np.cos(2 * np.pi * np.arange(1 << phase_bits) / (1 << phase_bits)))
    return table[a], table[(a - (1 << phase_bits) // 4) % (1 << phase_bits)]


def mixer(i, q, c, s) -> tuple[np.ndarray, np.ndarray]:
    """(i + jq) * (c - js): 15 + 16 fraction bits, rounded to 16."""
    return clip(round_even_shift(i * c + q * s, 15)), clip(round_even_shift(q * c - i * s, 15))


def fir(x: np.ndarray) -> np.ndarray:
    """Causal: output n uses inputs n, n-1 ... n-32. 16 + 17 fraction bits, rounded to 16."""
    return clip(round_even_shift(np.convolve(x, taps())[: len(x)], 17))


def tuner(i: np.ndarray, q: np.ndarray, step: int, phase_bits: int = PHASE_BITS) -> tuple[np.ndarray, np.ndarray]:
    bi, bq = mixer(np.asarray(i, np.int64), np.asarray(q, np.int64), *nco(step, len(i), phase_bits))
    return fir(bi), fir(bq)


def tone(mhz: float, amp: float, count: int, noise: float = 0.0, seed: int = 1) -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    x = amp * np.exp(2j * np.pi * (mhz / FS * np.arange(count) + rng.random()))
    x = x + noise * (rng.standard_normal(count) + 1j * rng.standard_normal(count))
    return (clip(round_half_up(x.real * 2**15), 16), clip(round_half_up(x.imag * 2**15), 16))


def write_vectors(folder: Path, i, q, step: int, phase_bits: int = PHASE_BITS) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    np.savetxt(folder / "in.txt", np.column_stack([i, q]), fmt="%d", header=str(step), comments="")
    np.savetxt(folder / "expected.txt", np.column_stack(tuner(i, q, step, phase_bits)), fmt="%d")
    return folder


def taps_header() -> str:
    t = taps()[: HALF + 1]
    rows = [", ".join(f"{v}.0 / 131072" for v in t[r : r + 4]) for r in range(0, len(t), 4)]
    return ("// SPDX-FileCopyrightText: 2026 Apexia LLC\n// SPDX-License-Identifier: MIT\n//\n"
            "// Written by tuner_model.py --taps. Do not edit. Taps 0 to 16 of 33; the rest mirror them.\n"
            "#ifndef C140_TAPS_H\n#define C140_TAPS_H\n\n"
            f"const int TAPS = {TAPS};\nconst int HALF = {HALF};                                       // the middle tap\n"
            "#define TAPS_LIST { \\\n  " + ", \\\n  ".join(rows) + " }\n\n#endif\n")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--taps", type=Path, metavar="FILE")
    ap.add_argument("--vectors", type=Path, metavar="FOLDER")
    args = ap.parse_args()
    if args.taps:
        args.taps.write_text(taps_header(), encoding="ascii")
    if args.vectors:
        i, q = tone(41.3, 0.7, 2048, noise=0.01)
        write_vectors(args.vectors, i, q, tuning_word(38.4))
    if not (args.taps or args.vectors):
        h = taps()
        f = np.fft.rfft(h / 2**17, 4096)
        mag = 20 * np.log10(np.abs(f) + 1e-12)
        edge = np.arange(len(mag)) * FS / 4096
        print(f"{TAPS} taps, sum {h.sum()} of 131072, largest {h.max()}")
        print(f"pass band within 0.1 dB up to {edge[mag > -0.1].max():.1f} MHz, stop band below -60 dB from "
              f"{edge[mag > -60].max():.1f} MHz, worst {mag[edge > edge[mag > -60].max() + 0.1].max():.1f} dB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
