#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Ten ways a model and its RTL disagree, each made from the same right answer.

The right answer is 512 samples of 16-bit I and Q: a tone and some noise.
"""
from __future__ import annotations

import numpy as np

N = 512
TOP = 32767


def golden(seed: int = 7) -> np.ndarray:
    """Integers, as complex numbers."""
    rng = np.random.default_rng(seed)
    n = np.arange(N)
    x = 12000 * np.exp(2j * np.pi * 0.0537 * n) + rng.normal(0, 900, N) + 1j * rng.normal(0, 900, N)
    return np.round(x.real) + 1j * np.round(x.imag)


def late(x: np.ndarray, k: int) -> np.ndarray:
    return np.concatenate([np.zeros(k, dtype=complex), x[:-k]])


def bit_reversed(x: np.ndarray) -> np.ndarray:
    bits = int(np.log2(len(x)))
    return x[[int(format(k, f"0{bits}b")[::-1], 2) for k in range(len(x))]]


def cases(x: np.ndarray) -> dict[str, np.ndarray]:
    wrapped = ((x.real + 8192) % 16384) - 8192 + 1j * x.imag        # I kept in 14 bits, not 16
    return {
        "same": x.copy(),
        "late": late(x, 1),
        "much later": late(x, 37),
        "scaled": 2 * x,
        "scaled down": np.floor(x.real / 8) + 1j * np.floor(x.imag / 8),
        "rounding": x - (np.arange(N) % 2),
        "conjugate": x.conj(),
        "swapped": x.imag + 1j * x.real,
        "skewed": x.real + 1j * late(x, 1).imag,
        "reordered": bit_reversed(x),
        "wrapped": wrapped,
    }


if __name__ == "__main__":
    import diagnose
    x = golden()
    for name, y in cases(x).items():
        err = np.abs(y - x)
        print(f"{name:<12} {np.count_nonzero(err):>3} of {N} differ, by up to {err.max():>6.0f}: {diagnose.diagnose(x, y)}")
