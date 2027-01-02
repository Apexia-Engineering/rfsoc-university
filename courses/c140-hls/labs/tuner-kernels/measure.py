#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Measure the kernels the way you would measure hardware: send a tone, look at the spectrum.

    python3 measure.py spurs     largest spur of the oscillator against its table size
    python3 measure.py image     image of a tone against the oscillator's frequency
    python3 measure.py delay     the kernel against np.convolve, at every shift from 0 to 20

Every number comes from the C++ kernel, compiled with g++.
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
import tuner_model as model  # noqa: E402


@functools.lru_cache(maxsize=None)
def program(bench: str, phase_bits: int, late_sine: bool = False):
    defines: dict[str, object] = {"PHASE_BITS": phase_bits}
    if late_sine:
        defines["FAULT_LATE_SINE"] = True
    return hlslab.build(HERE / "tests" / "x", (["tuner.cpp"] if bench == "tb_tuner.cpp" else []) + [bench], defines)


def kernel(i, q, step: int, late_sine: bool = False) -> np.ndarray:
    """Samples through the C++ tuner. Complex, 1.0 is full scale."""
    run = program("tb_tuner.cpp", model.PHASE_BITS, late_sine)
    with tempfile.TemporaryDirectory() as tmp:
        folder = model.write_vectors(Path(tmp), i, q, step)
        done = run(folder)
        if done.returncode == 2:
            raise RuntimeError(done.stdout + done.stderr)
        y = np.loadtxt(folder / "kernel.txt")
    return (y[:, 0] + 1j * y[:, 1]) / 2**16


def oscillator(step: int, count: int, phase_bits: int = model.PHASE_BITS) -> np.ndarray:
    """cos + j sin from the C++ oscillator."""
    y = np.array(program("tb_nco.cpp", phase_bits)(step, count).stdout.split(), float).reshape(-1, 2)
    return (y[:, 0] + 1j * y[:, 1]) / 2**16


def spectrum(x: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """(MHz, dB). The window's side lobes are below -150 dB, and four times as many bins as samples
    put a bin near the top of every line, so levels are right to 0.05 dB."""
    w, n = np.kaiser(len(x), 20.0), 4 * len(x)
    s = np.fft.fftshift(np.fft.fft(x * w, n)) / w.sum()
    return np.fft.fftshift(np.fft.fftfreq(n, 1 / model.FS)), 20 * np.log10(np.abs(s) + 1e-12)


def level(f: np.ndarray, s: np.ndarray, mhz: float, reach: int = 24) -> float:
    k = int(np.argmin(np.abs(f - mhz)))
    return float(s[max(k - reach, 0) : k + reach + 1].max())


def largest_spur(x: np.ndarray) -> float:
    """The largest line besides the tone itself, in dBc."""
    _, s = spectrum(x)
    k = int(np.argmax(s))
    s = s - s[k]
    s[max(k - 48, 0) : k + 49] = -300                       # the tone and the skirt of the window
    return float(s.max())


def worst_word(phase_bits: int) -> int:
    """Near 12.5 MHz, with exactly one bit cut off: the phase error then only has two values."""
    one_bit = 1 << (32 - phase_bits - 1)
    return (model.tuning_word(12.5) // one_bit | 1) * one_bit


def spurs() -> None:
    print("phase bits   -6.02 P   13.37 MHz   12.5 MHz   worst word   largest spur, dBc")
    for p in (8, 10, 12, 14):
        words = (model.tuning_word(13.37), model.tuning_word(12.5), worst_word(p))
        got = [largest_spur(oscillator(w, 4096, p)) for w in words]
        print(f"{p:10}{-6.02 * p:10.1f}{got[0]:12.1f}{got[1]:11.1f}{got[2]:13.1f}")


def image() -> list[tuple[float, float, float]]:
    """A tone 9 MHz below the oscillator must land at -9 MHz. A sine and cosine that are not a
    quarter turn apart also turn a part of it the other way, which lands at -9 MHz + 2 x oscillator."""
    rows = []
    print("oscillator   image, healthy   image, sine one sample late")
    for lo in (1.536, 3.072, 6.144, 12.288):
        i, q = model.tone(lo - 9.0, 0.7, 4096)
        out = []
        for late in (False, True):
            f, s = spectrum(kernel(i, q, model.tuning_word(lo), late_sine=late)[64:])
            out.append(level(f, s, -9.0 + 2 * lo) - level(f, s, -9.0))
        rows.append((lo, *out))
        print(f"{lo:7.3f} MHz{out[0]:12.1f} dBc{out[1]:18.1f} dBc")
    return rows


def delay() -> None:
    step = model.tuning_word(38.4)
    i, q = model.tone(41.3, 0.7, 4096, noise=0.01)
    y = kernel(i, q, step)
    c, s = model.nco(step, len(i))
    mixed = (i + 1j * q) * (c - 1j * s) / 2**31
    ref = np.convolve(mixed, model.taps() / 2**17, mode="same")    # NumPy's centred filter
    print("shift   error, dB relative to the signal")
    for shift in (0, 1, 15, 16, 17):
        a, b = y[200 + shift : 3800 + shift], ref[200:3800]
        print(f"{shift:5}{10 * np.log10(np.mean(np.abs(a - b) ** 2) / np.mean(np.abs(b) ** 2)):10.1f}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("what", choices=["spurs", "image", "delay"])
    globals()[ap.parse_args().what]()
