#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Make a waveform that loops without a click, and put it in the order the DAC plays it. 120 module 12.

    python3 wavegen.py tone --rf 1300                 nearest coherent tone for a 16384-sample loop
    python3 wavegen.py tone --rf 1300 --n 16128       the same with a length that fits exactly
    python3 wavegen.py lengths --rf 1300 --max 16384  loop lengths that hold this tone exactly
    python3 wavegen.py click --rf 1300 --n 1024       what a loop that does not close looks like

Complex baseband at --fs MSPS (307.2), mixed up by the DAC's NCO at --nco MHz (1228.8).
"""
from __future__ import annotations

import argparse
from fractions import Fraction

import numpy as np

FS, NCO = 307.2, 1228.8


def coherent(rf: float, n: int, fs: float = FS, nco: float = NCO) -> tuple[int, float]:
    """(whole cycles in the loop, the RF frequency that really gives)."""
    k = round((rf - nco) * n / fs)
    return k, nco + k * fs / n


def exact_lengths(rf: float, top: int, fs: float = FS, nco: float = NCO) -> list[int]:
    """Loop lengths up to `top` in which the tone makes a whole number of cycles."""
    step = (Fraction(str(rf)) - Fraction(str(nco))) / Fraction(str(fs))
    return list(range(step.denominator, top + 1, step.denominator))


def tone(k: float, n: int, amp: float, phase: float = 0.0) -> np.ndarray:
    """k cycles in n samples. k may be a fraction, if you want to hear the click."""
    return amp * np.exp(2j * np.pi * (k * np.arange(n) / n + phase))


def crest_db(x: np.ndarray) -> float:
    """Peak to average power."""
    p = np.abs(x) ** 2
    return float(10 * np.log10(p.max() / p.mean()))


def to_words(x: np.ndarray) -> np.ndarray:
    """Complex samples -> 32-bit words, I in the low half. Refuses anything that would clip.

    A Gen 3 RF-DAC has 14 bits and takes the top 14 of each 16-bit sample."""
    peak = max(np.abs(x.real).max(), np.abs(x.imag).max())
    if peak > 32767 / 32768:
        raise ValueError(f"peak of I or Q is {peak:.3f} of full scale: back off {20 * np.log10(peak) + 0.01:.1f} dB or more")
    i = np.round(x.real * 32768).astype(np.int64) & 0xFFFF
    q = np.round(x.imag * 32768).astype(np.int64) & 0xFFFF
    return (i | q << 16).astype(np.uint32)


def from_words(w: np.ndarray) -> np.ndarray:
    w = np.asarray(w, np.uint32)
    half = lambda v: v.astype(np.uint16).astype(np.int16) / 32768.0          # noqa: E731
    return half(w & 0xFFFF) + 1j * half(w >> 16)


def beats(words: np.ndarray, per_clock: int) -> list[int]:
    """Words -> one wide integer per clock, the oldest sample in the lowest bits."""
    if len(words) % per_clock:
        raise ValueError(f"{len(words)} samples do not fill beats of {per_clock}")
    rows = np.asarray(words, dtype=object).reshape(-1, per_clock)
    return [sum(int(w) << 32 * lane for lane, w in enumerate(row)) for row in rows]


def spectrum(x: np.ndarray, fs: float = FS, nco: float = NCO) -> tuple[np.ndarray, np.ndarray]:
    """(RF MHz, dBFS), Blackman-Harris window."""
    n = len(x)
    t = 2 * np.pi * np.arange(n) / n
    w = 0.35875 - 0.48829 * np.cos(t) + 0.14128 * np.cos(2 * t) - 0.01168 * np.cos(3 * t)
    s = np.abs(np.fft.fftshift(np.fft.fft(x * w))) / w.sum()
    return nco + np.fft.fftshift(np.fft.fftfreq(n)) * fs, 20 * np.log10(np.maximum(s, 1e-9))


def looped(x: np.ndarray, samples: int) -> np.ndarray:
    return np.resize(x, samples)


def lines(mhz: np.ndarray, db: np.ndarray, top: int = 7, guard: int = 6) -> list[tuple[float, float]]:
    """The strongest separate lines, strongest first."""
    db, out = db.copy(), []
    for _ in range(top):
        k = int(np.argmax(db))
        out.append((float(mhz[k]), float(db[k])))
        db[max(k - guard, 0):k + guard + 1] = -400
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["tone", "lengths", "click"])
    ap.add_argument("--rf", type=float, required=True)
    ap.add_argument("--n", type=int, default=16384)
    ap.add_argument("--amp", type=float, default=0.3535, help="1.0 is full scale (default 0.3535)")
    ap.add_argument("--max", type=int, default=16384)
    a = ap.parse_args(argv)
    if a.what == "lengths":
        n = exact_lengths(a.rf, a.max)
        print(f"{a.rf:g} MHz closes in every multiple of {n[0]} samples; the longest up to {a.max} is {n[-1]}" if n
              else f"no length up to {a.max} holds {a.rf:g} MHz exactly")
        return 0
    k, real = coherent(a.rf, a.n)
    if a.what == "tone":
        x = tone(k, a.n, a.amp)
        words = to_words(x)
        print(f"{a.n} samples, {a.n / FS:.2f} us, grid {FS / a.n * 1000:.3f} kHz")
        print(f"{k} whole cycles: {real:.6f} MHz, {(real - a.rf) * 1000:+.3f} kHz from {a.rf:g}")
        print(f"first words: {' '.join(f'0x{int(w):08X}' for w in words[:4])}")
        return 0
    exact = (a.rf - NCO) * a.n / FS
    f, db = spectrum(looped(tone(exact, a.n, a.amp), 1 << 18))
    print(f"{exact:.3f} cycles in {a.n} samples: the phase jumps {360 * (round(exact) - exact):+.0f} degrees at every "
          f"loop start, {FS / a.n * 1000:.1f} thousand times a second")
    for m, level in lines(f, db, guard=12):
        print(f"  {m:10.3f} MHz {level:7.1f} dBFS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
