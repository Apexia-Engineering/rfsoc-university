#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""A 16-channel polyphase channelizer in NumPy, bit for bit, and the files for the test bench.

    python3 model.py                          what the prototype filter does
    python3 model.py --taps src/prototype.h   write its taps for C++
    python3 model.py --vectors build/vectors  in.txt and expected.txt for Vitis HLS

Formats: samples Q1.15, taps Q1.17, branches and channels Q2.22. Frequencies in MHz.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "capstone" / "model"))
import spectrum_model as golden  # noqa: E402  (its fft_fixed works for any power of two)

FS = 307.2                      # complex samples per microsecond
M, P = 16, 8                    # channels, taps per branch
TAPS = M * P
KAISER = 8.0                    # about 80 dB of stop band


def prototype() -> np.ndarray:
    """A low-pass filter one channel wide, as Q1.17. Its taps sum to M, which the FFT's 1/M undoes."""
    k = np.arange(TAPS) - (TAPS - 1) / 2
    h = np.sinc(k / M) * np.kaiser(TAPS, KAISER)
    return np.floor(h / h.sum() * M * 2**17 + 0.5).astype(np.int64)


def branches(x: np.ndarray, commutator: str = "right") -> np.ndarray:
    """(frames, M) filter outputs, in order of arrival. Frame f holds samples f*M to f*M + M - 1.

    The sample that arrives at place r of its frame has age M - 1 - r when the frame is complete.
    The taps for that age, and for the same age in older frames, are h[M - 1 - r + pM]."""
    h = prototype().reshape(P, M)
    frames = len(x) // M
    old = np.concatenate([np.zeros((P - 1) * M, np.int64), np.asarray(x[: frames * M], np.int64)]).reshape(-1, M)
    total = np.zeros((frames, M), np.int64)
    for p in range(P):
        total += old[P - 1 - p : P - 1 - p + frames] * (h[p, ::-1] if commutator == "right" else h[p])
    return golden.round_even_shift(total, 15 + 17 - 22)


def channelize(i, q, commutator: str = "right", natural: bool = True) -> np.ndarray:
    """(frames, M) complex integers, channel 0 first."""
    re, im = golden.fft_fixed(branches(i, commutator), branches(q, commutator))
    y = re + 1j * im
    return y if natural else y[:, golden.bit_reverse(M)]


def centre_mhz(k: int) -> float:
    """Channel k is centred here. Channels above 8 are the negative frequencies."""
    return (k if k < M // 2 else k - M) * FS / M


def tone(mhz: float, amp: float, count: int, noise: float = 0.0, seed: int = 1):
    rng = np.random.default_rng(seed)
    x = amp * np.exp(2j * np.pi * (mhz / FS * np.arange(count) + rng.random()))
    x = x + noise * (rng.standard_normal(count) + 1j * rng.standard_normal(count))
    return tuple(np.clip(np.round(v * 2**15), -2**15, 2**15 - 1).astype(np.int64) for v in (x.real, x.imag))


def write_vectors(folder: Path, i, q) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    y = channelize(i, q).ravel()
    np.savetxt(folder / "in.txt", np.column_stack([i, q]), fmt="%d")
    np.savetxt(folder / "expected.txt", np.column_stack([y.real, y.imag]), fmt="%d")
    return folder


def taps_header() -> str:
    rows = []
    for p, row in enumerate(prototype().reshape(P, M)):
        text = ", ".join(f"{v}.0 / 131072" for v in row)
        words, lines = text.split(", "), []
        for k in range(0, M, 4):
            lines.append("    " + ", ".join(words[k : k + 4]))
        rows.append("  { \\\n" + ", \\\n".join(lines) + " }")
    return ("// SPDX-FileCopyrightText: 2026 Apexia LLC\n// SPDX-License-Identifier: MIT\n//\n"
            "// Written by model.py --taps. Do not edit. Row p, column m holds tap p * 16 + m.\n"
            "#ifndef C140_PROTOTYPE_H\n#define C140_PROTOTYPE_H\n\n"
            f"const int LOG2M = {M.bit_length() - 1};                                      // log2 of the number of channels\n"
            f"const int M = 1 << LOG2M;\nconst int P = {P};                                          // taps per branch\n"
            "#define PROTOTYPE { \\\n" + ", \\\n".join(rows) + " }\n\n#endif\n")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--taps", type=Path, metavar="FILE")
    ap.add_argument("--vectors", type=Path, metavar="FOLDER")
    args = ap.parse_args()
    if args.taps:
        args.taps.write_text(taps_header(), encoding="ascii")
    if args.vectors:
        write_vectors(args.vectors, *tone(40.0, 0.7, 16 * 128, noise=0.01))
    if not (args.taps or args.vectors):
        h = prototype() / 2**17 / M
        f = np.arange(0, FS / 2, FS / 65536)
        mag = 20 * np.log10(np.abs(np.fft.fft(h, 65536)[: len(f)]) + 1e-12)
        at = lambda mhz: mag[int(round(mhz / FS * 65536))]  # noqa: E731
        print(f"{TAPS} taps, {P} per branch, channel spacing {FS / M:.1f} MHz")
        print(f"level at the channel's edge, {FS / M / 2:.1f} MHz from its centre: {at(FS / M / 2):.2f} dB")
        print(f"level at the next channel's centre: {at(FS / M):.1f} dB, worst beyond it {mag[f >= FS / M].max():.1f} dB")
        print(f"largest sum of |taps| in one branch: {np.abs(prototype()).reshape(P, M).sum(0).max() / 2**17:.3f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
