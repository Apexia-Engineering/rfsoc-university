# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Reference answer: name a mismatch.

`want` is the model and `got` is the RTL, both complex arrays of the same length holding integers.
"""
import numpy as np


def find_lag(want: np.ndarray, got: np.ndarray, most: int = 64) -> int:
    """How many samples late `got` is, 0 to `most`: the shift that lines the two up best.

    Slide one along the other, and at each shift ask how alike the overlapping parts are, in a
    way that a change of scale does not affect. np.vdot(a, b) is sum(conj(a) * b)."""
    def alike(lag):
        a, b = want[:len(want) - lag], got[lag:]
        size = np.linalg.norm(a) * np.linalg.norm(b)
        return np.vdot(a, b).real / size if size else 0.0
    return max(range(most + 1), key=alike)


def find_gain(want: np.ndarray, got: np.ndarray) -> float:
    """The single number g that makes g * want closest to got, in the least-squares sense."""
    energy = np.vdot(want, want).real
    return float(np.vdot(want, got).real / energy) if energy else 0.0


def diagnose(want: np.ndarray, got: np.ndarray) -> str:
    """The cheapest explanation first: delay, then scale, then the ones that change the signal."""
    def fits(a, b, slack=1.5):
        g = find_gain(a, b)
        return bool(np.all(np.abs(b - g * a) <= slack * max(1.0, abs(g)))), g

    if np.array_equal(want, got):
        return "identical"
    if np.max(np.abs(got - want)) <= 1.5:
        return "rounding: never more than 1 apart"
    for name, a in (("", want), ("conjugate: Q has the wrong sign, ", want.conj()),
                    ("I and Q are swapped, ", want.imag + 1j * want.real)):
        lag = find_lag(a, got)
        ok, g = fits(a[:len(a) - lag], got[lag:])
        if ok:
            parts = [name.rstrip(", ")] if name else []
            parts += [f"{lag} sample{'s' if lag > 1 else ''} late"] if lag else []
            parts += [f"scaled by {g:.4g}"] if abs(g - 1) > 0.01 else []
            return ", ".join(parts)
    for lag in (1, 2, 3):
        if (np.array_equal(want.real[lag:], got.real[lag:]) and np.array_equal(want.imag[:-lag], got.imag[lag:])):
            return f"I and Q are {lag} sample{'s' if lag > 1 else ''} apart: one branch has an extra register"
    if np.allclose(np.sort_complex(want), np.sort_complex(got)):
        return "the same values in another order"
    return "none of these: look for an overflow, then for a wrong coefficient"
