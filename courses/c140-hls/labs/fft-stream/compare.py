#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Three FFTs of the same samples: the HLS kernel, the golden model, and NumPy in double precision.

    python3 compare.py                      the kernel as it is
    python3 compare.py --twiddle-bits 12    the kernel with shorter twiddles

The difference of two spectra is given as one number in dB: the power of the difference, summed
over all bins, over the power of the spectrum. Divided by 6.02 that is a number of bits, and
somewhere in the chain there is usually a word with about that many.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parents[3] / "capstone" / "model"))
import hlslab  # noqa: E402
import spectrum_model as model  # noqa: E402

N = model.NFFT


def kernel_fft(re: np.ndarray, im: np.ndarray, twiddle_bits: int = 18) -> np.ndarray:
    """Frames of Q2.22 integers through the C++ kernel. Complex integers, natural order."""
    frames = len(re) // N
    run = hlslab.build(HERE / "tests" / "x", ["tb_fft.cpp"], {"TWIDDLE_BITS": twiddle_bits})
    (HERE / "build").mkdir(exist_ok=True)
    import subprocess
    exe = run.__closure__  # noqa: F841  (hlslab.run takes arguments only, so the samples go in by file)
    raise NotImplementedError


def main() -> int:
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
