# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The bit-true model of gain.sv in NumPy, and a report on how good the rounding is.

    python gain_model.py        error of truncation against rounding, on 10,000 random pairs
"""
from __future__ import annotations

import numpy as np

ONE = 1 << 14  # 1.0 in Q2.14


def gain(x: np.ndarray, g: np.ndarray | int) -> np.ndarray:
    """Exactly what the hardware must give: multiply, add half a step, shift, hold at the ends."""
    product = np.asarray(x, dtype=np.int64) * np.asarray(g, dtype=np.int64)
    return np.clip((product + ONE // 2) >> 14, -32768, 32767)


def gain_truncated(x: np.ndarray, g: np.ndarray | int) -> np.ndarray:
    """The same without the rounding step. NumPy's >> on signed numbers keeps the sign, like >>>."""
    product = np.asarray(x, dtype=np.int64) * np.asarray(g, dtype=np.int64)
    return np.clip(product >> 14, -32768, 32767)


def report(name: str, y: np.ndarray, ideal: np.ndarray) -> None:
    err = y - ideal
    print(f"{name:10} mean {err.mean():+.3f}   smallest {err.min():+.3f}   largest {err.max():+.3f}   (output steps)")


if __name__ == "__main__":
    rng = np.random.default_rng(5)
    x = rng.integers(-32768, 32768, 10_000)
    g = rng.integers(-ONE, ONE, 10_000)  # gains below 1.0, so nothing clips
    ideal = x * g / ONE
    report("truncated", gain_truncated(x, g), ideal)
    report("rounded", gain(x, g), ideal)
