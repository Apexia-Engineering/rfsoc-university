#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The X-engine in NumPy, bit for bit, and an experiment with its input level.

    python3 model.py      correlate the same noise at different levels into the 4-bit quantizer
"""
import numpy as np


def requant(x, coef, shift=16, w=4):
    """(integers, clip flags): x * coef / 2**shift, rounded to the nearest and limited to +-(2**(w-1) - 1).

    x holds integer real and imaginary parts.
    """
    top = 2 ** (w - 1) - 1
    re, im = ((np.asarray(p, np.int64) * int(coef) + (1 << (shift - 1))) >> shift for p in (x.real, x.imag))
    clip = (np.abs(re) > top) | (np.abs(im) > top)
    return np.clip(re, -top, top) + 1j * np.clip(im, -top, top), clip


def accumulate(a, b, acc_len):
    """aa, bb, ab for each whole accumulation. a and b are spectra x channels."""
    k = len(a) // acc_len
    fold = lambda p: p[: k * acc_len].reshape(k, acc_len, -1).sum(axis=1)         # noqa: E731
    return fold(a * np.conj(a)).real, fold(b * np.conj(b)).real, fold(a * np.conj(b))


def noise(rng, spectra, channels, rho, phase=0.7, rms=2000.0):
    """Two inputs of wide samples (rms per real part) with correlation rho and a phase."""
    w = lambda: (rng.standard_normal((spectra, channels)) + 1j * rng.standard_normal((spectra, channels)))   # noqa: E731
    s = w()
    a = np.sqrt(rho) * s + np.sqrt(1 - rho) * w()
    b = np.sqrt(rho) * s * np.exp(-1j * phase) + np.sqrt(1 - rho) * w()
    return np.round(a * rms), np.round(b * rms)


def main():
    rng = np.random.default_rng(12)
    spectra, channels, rho, rms = 40_000, 64, 0.02, 2000.0
    a, b = noise(rng, spectra, channels, rho, rms=rms)
    full = np.sum(a * np.conj(b)) / np.sqrt(np.sum(np.abs(a) ** 2) * np.sum(np.abs(b) ** 2))
    print(f"correlation put in {rho}, phase 40.1 deg. Without quantizing: {abs(full):.4f}, {np.degrees(np.angle(full)):.1f} deg (simulated)")
    print("  rms in steps    clipped   correlation    phase    rms read back")
    for level in (0.1, 0.25, 0.5, 1.0, 2.0, 2.83, 4.0, 8.0):
        coef = round(level / rms * 2 ** 16)
        qa, ca = requant(a, coef)
        qb, _ = requant(b, coef)
        aa, bb, ab = (x[0].sum() for x in accumulate(qa, qb, spectra))
        if aa == 0 or bb == 0:
            print(f"  {level:12.2f}   {ca.mean():8.3%}   every sample is 0")
            continue
        v = ab / np.sqrt(aa * bb)
        print(f"  {level:12.2f}   {ca.mean():8.3%}        {abs(v):.4f}   {np.degrees(np.angle(v)):6.1f}   "
              f"{np.sqrt(aa / spectra / channels / 2):14.3f}")


if __name__ == "__main__":
    main()
