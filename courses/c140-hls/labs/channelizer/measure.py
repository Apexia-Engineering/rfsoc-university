#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Send a tone through the C++ channelizer and print the level of every channel.

    python3 measure.py 59.5          a tone at 59.5 MHz, 1.9 MHz above the centre of channel 3
    python3 measure.py --sweep       which channel answers to a tone in the middle of each channel
"""
from __future__ import annotations

import argparse
import functools
import sys
import tempfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import hlslab  # noqa: E402
import model  # noqa: E402


@functools.lru_cache(maxsize=None)
def program():
    return hlslab.build(HERE / "tests" / "x", ["channelizer.cpp", "tb_channelizer.cpp"])


def kernel(i, q) -> np.ndarray:
    """(frames, 16) channel outputs, 1.0 is full scale."""
    with tempfile.TemporaryDirectory() as tmp:
        folder = model.write_vectors(Path(tmp), i, q)
        done = program()(folder)
        if done.returncode == 2:
            raise RuntimeError(done.stdout + done.stderr)
        y = np.loadtxt(folder / "kernel.txt")
    return (y[:, 0] + 1j * y[:, 1]).reshape(-1, model.M) / 2**22


def levels(y: np.ndarray) -> np.ndarray:
    """Mean power of each channel in dBFS, without the frames in which the filters fill."""
    return 10 * np.log10(np.mean(np.abs(y[2 * model.P :]) ** 2, axis=0) + 1e-15)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("mhz", type=float, nargs="?", default=59.5)
    ap.add_argument("--amp", type=float, default=0.5)
    ap.add_argument("--sweep", action="store_true")
    args = ap.parse_args()
    if args.sweep:
        print("tone (MHz)   true channel   strongest   next strongest")
        for k in range(0, model.M, 3):
            f = model.centre_mhz(k) + 1.9
            s = levels(kernel(*model.tone(f, args.amp, 16 * 128)))
            best = np.argsort(s)[::-1]
            print(f"{f:10.1f}{k:13}{best[0]:12}   channel {best[1]} at {s[best[1]] - s[best[0]]:.1f} dB")
        return 0
    s = levels(kernel(*model.tone(args.mhz, args.amp, 16 * 128)))
    print("channel   centre (MHz)   level (dBFS)")
    for k in range(model.M):
        print(f"{k:7}{model.centre_mhz(k):15.1f}{s[k]:15.1f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
