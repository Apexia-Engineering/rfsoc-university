#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The capstone's chain with an FFT that HDL Coder really generated, judged against the golden model.

The FFT is the 4096-point one from the University of Strathclyde's spectrum analyzer: 16 bits in,
28 bits out, nothing scaled. Window, power and averaging are done here in NumPy with the formats
of matlab/spectrum_chain.m. Run `make fetch` in ../generated-hdl first. About a minute.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

import compare
from compare import sm

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "generated-hdl"))
import inventory  # noqa: E402
import simulate  # noqa: E402


def chain(i: np.ndarray, q: np.ndarray, avg_log2: int) -> np.ndarray:
    frames, n = 1 << avg_log2, sm.NFFT
    w = sm.hann()
    wi, wq = (sm.round_even_shift(v.reshape(frames, n) * w, 16) for v in (i, q))        # to sfix16_En15
    y, _ = simulate.fft(wi.ravel(), wq.ravel())                                         # sfix28_En15
    # Divide by 4096 by moving the binary point, sfix28_En27, then round to sfix24_En22.
    re, im = (sm.round_even_shift(v.astype(np.int64), 5) for v in (y.real, y.imag))
    return sm.average(sm.power(re, im).reshape(frames, n), avg_log2)


def main() -> int:
    if not (inventory.DESIGN.exists() or (simulate.BUILD / "obj").exists()):
        print("run `make fetch` in ../generated-hdl first")
        return 1
    k = compare.AVG_LOG2
    i, q = sm.simulate(compare.TONES, sm.NFFT << k)
    golden, got = sm.measure(i, q, k), chain(i, q, k)
    status = compare.report(compare.judge(golden, got))
    off = np.abs(sm.to_dbfs(got) - sm.to_dbfs(golden))
    b = int(np.argmax(off))
    print(f"      single worst bin {b}: {off[b]:.2f} dB off, at {sm.to_dbfs(golden)[b]:.1f} dBFS")
    return status


if __name__ == "__main__":
    raise SystemExit(main())
