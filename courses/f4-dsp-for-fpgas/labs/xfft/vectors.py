#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F4 module 6: make the stimulus for tb_xfft.sv, and judge what comes back.

    python3 vectors.py make  FOLDER [--schedule 2 2 2 3]
    python3 vectors.py check FOLDER [--schedule 2 2 2 3]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

import xfft

N, FRAMES, WIDTH = 256, 4, 16


def frames() -> np.ndarray:
    """Four frames: a tone on bin 5, a tone between bins, noise, and full-scale noise."""
    rng = np.random.default_rng(11)
    t = np.arange(N)
    rows = [0.9 * np.exp(2j * np.pi * 5 * t / N), 0.5 * np.exp(2j * np.pi * 40.3 * t / N),
            0.1 * (rng.normal(size=N) + 1j * rng.normal(size=N)),
            rng.choice([-1, 1], N) + 1j * rng.choice([-1, 1], N)]
    z = np.array(rows) * 32767
    return np.clip(np.rint(z.real), -32768, 32767) + 1j * np.clip(np.rint(z.imag), -32768, 32767)


def make(folder: Path, schedule: list[int]) -> None:
    word, width = xfft.config_word(N, schedule)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "config.txt").write_text(f"{word:0{width // 4}x}\n")
    (folder / "stimulus.txt").write_text("\n".join(f"{w:08x}" for w in xfft.pack_samples(frames().reshape(-1), WIDTH)) + "\n")


def check(folder: Path, schedule: list[int], min_snr: float = 35.0) -> tuple[list[float], list[bool]]:
    """(SNR of each frame against NumPy, overflow flag of each frame). Raises if the order is wrong.

    35 dB separates working from broken with room to spare: a scale factor of 2 gives
    6 dB and a wrong order about 0 dB, while rounding inside a 16-bit core leaves
    45 dB or more on these frames.
    """
    user, data, last = [], [], []
    for line in (folder / "output.txt").read_text().split("\n"):
        if line.strip():
            u, d, e = line.split()
            user.append(int(u, 16)), data.append(int(d, 16)), last.append(int(e))
    if len(data) != N * FRAMES:
        raise AssertionError(f"{len(data)} output beats, expected {N * FRAMES}")
    index = [u & 0xFF for u in user]
    if index != list(range(N)) * FRAMES:
        raise AssertionError("XK_INDEX does not count 0 to 255 in every frame: is the core set to natural order?")
    if [i for i, e in enumerate(last) if e] != [N * (f + 1) - 1 for f in range(FRAMES)]:
        raise AssertionError("TLAST is not on the last beat of every frame")
    got = xfft.unpack_samples(data, WIDTH).reshape(FRAMES, N)
    want = np.fft.fft(frames(), axis=-1) / 2 ** sum(schedule)
    snr = [float(10 * np.log10(np.sum(abs(w) ** 2) / np.sum(abs(g - w) ** 2))) for g, w in zip(got, want)]
    over = [bool(u >> 8 & 1) for u in user[N - 1 :: N]]
    for f, (s, o) in enumerate(zip(snr, over)):
        print(f"frame {f}: SNR against NumPy {s:5.1f} dB{'  OVERFLOW' if o else ''}")
        if not o and s < min_snr:
            raise AssertionError(f"frame {f} has no overflow flag but only {s:.1f} dB: wrong scaling, order or packing")
    return snr, over


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["make", "check"])
    ap.add_argument("folder", type=Path)
    ap.add_argument("--schedule", type=int, nargs="+", default=xfft.safe_schedule(N))
    a = ap.parse_args()
    if a.what == "make":
        make(a.folder, a.schedule)
        return
    try:
        _, over = check(a.folder, a.schedule)
    except AssertionError as e:
        sys.exit(f"xfft check: FAIL, {e}")
    print("xfft check: PASS" if not any(over) else "xfft check: the core reported an overflow, so those frames are not usable")


if __name__ == "__main__":
    main()
