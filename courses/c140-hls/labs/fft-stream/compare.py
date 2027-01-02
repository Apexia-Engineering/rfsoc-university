#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Three FFTs of the same samples: the HLS kernel, the golden model, and NumPy in double precision.

    python3 compare.py                      the kernel as it is
    python3 compare.py --twiddle-bits 12    the kernel with shorter twiddles

The difference of two spectra is one number in dB: the power of the difference, summed over all
bins, over the power of the spectrum. Divide it by 6.02 and you have a number of bits, and when
something is wrong there is usually a word in the chain with about that many.
"""
from __future__ import annotations

import argparse
import sys
import tempfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parents[3] / "capstone" / "model"))
import hlslab  # noqa: E402
import spectrum_model as model  # noqa: E402

N = model.NFFT


def kernel_fft(re: np.ndarray, im: np.ndarray, twiddle_bits: int = 18) -> tuple[np.ndarray, np.ndarray]:
    """Frames of Q2.22 integers (frames, N) through the C++ kernel, natural order out."""
    run = hlslab.build(HERE / "tests" / "x", ["tb_fft.cpp"], {"TWIDDLE_BITS": twiddle_bits})
    frames = re.shape[0]
    with tempfile.TemporaryDirectory() as tmp:
        given, got = Path(tmp) / "in.txt", Path(tmp) / "out.txt"
        np.savetxt(given, np.column_stack([re.ravel(), im.ravel()]), fmt="%d")
        done = run(frames.bit_length() - 1, given, got)
        if done.returncode:
            raise RuntimeError(f"tb_fft returned {done.returncode}: {done.stderr}")
        y = np.loadtxt(got, dtype=np.int64).reshape(frames, N, 2)
    order = model.bit_reverse(N)
    return y[:, order, 0], y[:, order, 1]


def difference_db(a: np.ndarray, b: np.ndarray) -> float:
    """Power of a - b over the power of b, in dB. -inf when they are identical."""
    d = np.sum(np.abs(a - b) ** 2) / np.sum(np.abs(b) ** 2)
    return float(10 * np.log10(d)) if d > 0 else float("-inf")


def spectra(twiddle_bits: int = 18, seed: int = 1) -> dict[str, np.ndarray]:
    """The same windowed samples, a strong tone and a weak one in noise, three ways."""
    i, q = model.simulate([(1300.0, 0.25), (1250.0, 0.001)], N, seed=seed)
    re, im = model.apply_window(i.reshape(1, N), q.reshape(1, N))
    kr, ki = kernel_fft(re, im, twiddle_bits)
    gr, gi = model.fft_fixed(re, im)
    return {"kernel": kr + 1j * ki, "golden": gr + 1j * gi, "numpy": np.fft.fft(re + 1j * im) / N}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--twiddle-bits", type=int, default=18)
    args = ap.parse_args()
    s = spectra(args.twiddle_bits)
    for a, b in (("golden", "numpy"), ("kernel", "numpy"), ("kernel", "golden")):
        d = difference_db(s[a], s[b])
        says = "identical" if d == float("-inf") else f"{d:7.1f} dB, as if {-d / 6.02:.1f} bits"
        print(f"{a} against {b:7} {says}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
