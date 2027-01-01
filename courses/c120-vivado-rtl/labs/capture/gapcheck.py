#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Find missing samples in a capture of one tone. 120 module 11.

A tone's phase moves by the same amount from every sample to the next. Where samples are
missing it jumps, and nothing else in a loopback does that.

    python3 gapcheck.py capture.npy --fs 307.2        complex samples saved with numpy.save
    python3 gapcheck.py --demo                        a clean capture, then three with losses

What it cannot see: a gap in which the tone turns a whole number of times. Losses come in
whole beats, so keep the tone's offset from the NCO away from multiples of fs / (samples in a beat).
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass

import numpy as np


@dataclass
class Report:
    cycles: float                       # tone frequency, cycles per sample
    snr_db: float
    places: list[tuple[int, float]]     # (index of the first sample after the gap, phase jump in cycles)


def tone_cycles(x: np.ndarray) -> float:
    """Frequency in cycles per sample from the average turn between neighbours."""
    return float(np.angle(np.sum(x[1:] * np.conj(x[:-1]))) / (2 * np.pi))


def check(x: np.ndarray, window: int = 32, threshold: float = 0.03) -> Report:
    """threshold in cycles. Each side of a point is averaged over `window` samples first."""
    x = np.asarray(x, complex)
    k = int(np.argmax(np.abs(np.fft.fft(x * np.hanning(len(x))))))
    n = np.arange(len(x))
    y = x * np.exp(-2j * np.pi * k * n / len(x))            # near zero now, whatever the tone was
    c = np.concatenate([[0], np.cumsum(y)])
    means = (c[window:] - c[:-window]) / window             # means[i] = average of y[i : i + window]
    turn = np.angle(means[window:] * np.conj(means[:-window])) / (2 * np.pi)   # at sample i + window
    slope = float(np.median(turn))
    jump = (turn - slope + 0.5) % 1.0 - 0.5
    places = []
    hot = np.flatnonzero(np.abs(jump) > threshold)
    for group in np.split(hot, np.flatnonzero(np.diff(hot) > window // 2) + 1) if len(hot) else []:
        at = group[int(np.argmax(np.abs(jump[group])))]
        places.append((int(at) + window, float(jump[at])))
    cycles = (k / len(x) + slope / window + 0.5) % 1.0 - 0.5
    flat = y * np.exp(-2j * np.pi * slope / window * n)     # the tone stands still; what moves is noise
    blocks = flat[:len(x) // window * window].reshape(-1, window)
    mean = blocks.mean(axis=1, keepdims=True)
    noise = np.median(np.mean(np.abs(blocks - mean) ** 2, axis=1)) * window / (window - 1)
    tone = np.median(np.abs(mean) ** 2) - noise / window
    return Report(cycles, 10 * np.log10(max(tone, 1e-30) / max(noise, 1e-30)), places)


def lost_samples(cycles: float, jump: float, beat: int = 1, top: int = 4096, tol: float = 0.01) -> list[int]:
    """Gap lengths, in whole beats, that explain the jump. Several do: a phase repeats every turn."""
    g = np.arange(beat, top + 1, beat)
    off = (cycles * g - jump + 0.5) % 1.0 - 0.5
    return [int(v) for v in g[np.abs(off) < tol]]


def describe(r: Report, fs: float, samples: int) -> str:
    if r.snr_db < 10:
        return (f"{samples} samples: no steady tone stands out, so this test says nothing. "
                "Send a stronger tone, or if the jumps are closer than 64 samples use --window 8")
    head = f"{samples} samples, tone at {r.cycles * fs:+.3f} MHz from the centre, {r.snr_db:.0f} dB above the noise"
    if not r.places:
        return head + "\nno phase jumps: nothing is missing, or only whole turns are"
    lines = [f"  sample {i}: {360 * j:+.0f} degrees" for i, j in r.places[:8]]
    if len(r.places) > 1:
        gaps = np.diff([i for i, _ in r.places])
        lines.append(f"  spacing: {gaps.min()} to {gaps.max()} samples")
    return "\n".join([head, f"{len(r.places)} phase jump{'s' if len(r.places) > 1 else ''}:", *lines])


def demo_tone(n: int, offset_mhz: float = 71.2, fs: float = 307.2, amp: float = 0.25,
              noise_dbfs: float = -69.0, seed: int = 5) -> np.ndarray:
    """A simulated loopback tone: 1300 MHz with the NCO at 1228.8 MHz, and white noise."""
    rng = np.random.default_rng(seed)
    s = np.sqrt(10 ** (noise_dbfs / 10) / 2)
    return amp * np.exp(2j * np.pi * offset_mhz / fs * np.arange(n)) + s * (rng.standard_normal(n) + 1j * rng.standard_normal(n))


def drop(x: np.ndarray, at: int, count: int) -> np.ndarray:
    return np.concatenate([x[:at], x[at + count:]])


def slow_reader(x: np.ndarray, f_in: float, f_out: float, depth: int) -> np.ndarray:
    """What is left of x after a FIFO whose reader runs at f_out, one sample per clock on both sides."""
    keep, fill, credit = [], 0, 0.0
    for i in range(len(x)):
        credit = min(credit + f_out / f_in, 2.0)
        if credit >= 1 and fill > 0:
            fill, credit = fill - 1, credit - 1
        if fill < depth:
            fill += 1
            keep.append(i)
    return x[np.array(keep)]


def demo(fs: float = 307.2) -> None:
    x = demo_tone(5000)
    print("clean:\n" + describe(check(x[:4096]), fs, 4096))
    y = drop(x, 2000, 20)[:4096]
    print("\n20 samples lost at 2000:\n" + describe(check(y), fs, 4096))
    i, j = check(y).places[0]
    print("  gaps that fit, in beats of 4:", lost_samples(check(y).cycles, j, beat=4, top=120))
    z = demo_tone(5000, offset_mhz=76.8)
    print("\nthe same loss, with the tone at fs / 4:\n" + describe(check(drop(z, 2000, 20)[:4096]), fs, 4096))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", nargs="?", help="complex samples, as numpy.save writes them")
    ap.add_argument("--fs", type=float, default=307.2, help="sample rate, MSPS")
    ap.add_argument("--window", type=int, default=32, help="samples averaged on each side of a point")
    ap.add_argument("--demo", action="store_true")
    a = ap.parse_args(argv)
    if a.demo:
        demo(a.fs)
        return 0
    if not a.file:
        ap.error("give a file, or --demo")
    x = np.load(a.file, allow_pickle=False)
    r = check(x, a.window)
    print(describe(r, a.fs, len(x)))
    return 1 if r.places or r.snr_db < 10 else 0


if __name__ == "__main__":
    raise SystemExit(main())
