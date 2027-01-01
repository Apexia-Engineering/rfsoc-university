#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Send a tone through the C++ wide tuner and list the lines that come out.

    python3 measure.py                     a tone at 420 MHz, oscillator at 400 MHz
    python3 measure.py --tone 30 --lo 0    a slow tone, oscillator standing still
"""
from __future__ import annotations

import argparse
import functools
import sys
import tempfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import hlslab  # noqa: E402
import model  # noqa: E402


@functools.lru_cache(maxsize=None)
def program():
    return hlslab.build(HERE / "tests" / "x", ["wide.cpp", "tb_wide.cpp"])


def kernel(i, q, step: int) -> np.ndarray:
    with tempfile.TemporaryDirectory() as tmp:
        folder = model.write_vectors(Path(tmp), i, q, step)
        done = program()(folder)
        if done.returncode == 2:
            raise RuntimeError(done.stdout + done.stderr)
        y = np.loadtxt(folder / "kernel.txt")
    return (y[:, 0] + 1j * y[:, 1]) / 2**16


def lines(x: np.ndarray, fs: float, floor: float = -60.0) -> list[tuple[float, float]]:
    """(MHz, dBFS) of every local maximum above `floor`, strongest first."""
    w, n = np.kaiser(len(x), 14.0), 4 * len(x)
    s = 20 * np.log10(np.abs(np.fft.fftshift(np.fft.fft(x * w, n))) / w.sum() + 1e-12)
    f = np.fft.fftshift(np.fft.fftfreq(n, 1 / fs))
    out = []
    while s.max() > floor and len(out) < 12:
        k = int(np.argmax(s))
        out.append((float(f[k]), float(s[k])))
        s[max(k - 48, 0) : k + 49] = -300
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--tone", type=float, default=420.0)
    ap.add_argument("--lo", type=float, default=400.0)
    args = ap.parse_args()
    i, q = model.tone(args.tone, 0.5, 8 * 2048)
    y = kernel(i, q, model.tuning_word(args.lo))[32:]
    print(f"tone {args.tone:.1f} MHz at -6.0 dBFS, oscillator {args.lo:.1f} MHz: expect one line at {args.tone - args.lo:.1f} MHz")
    for f, db in lines(y, model.CLOCK):
        print(f"{f:9.2f} MHz{db:8.1f} dBFS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
