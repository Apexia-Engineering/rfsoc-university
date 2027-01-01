#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Is the sample order right? Every ordering fault puts lines at places you can work out.

    python3 -m rfsocu_capture.samples             each fault on a simulated 40 MHz tone
    python3 -m rfsocu_capture.samples --offset 60 another tone, MHz from the centre

Frequencies are fractions of the sample rate unless a name says MHz. Needs NumPy.
"""
from __future__ import annotations

import argparse

import numpy as np

FS = 307.2                                  # MHz, the capture path's complex sample rate
BEAT = 4                                    # samples in one 128-bit beat

FAULTS = {
    "none": "nothing wrong",
    "mirrored": "I and Q exchanged, or Q negated",
    "half-band": "every second sample negated, or the plot's two halves exchanged",
    "pair-swap": "samples 0 1 2 3 stored as 1 0 3 2",
    "beat-reversed": "samples 0 1 2 3 stored as 3 2 1 0",
    "iq-skew": "Q one sample late against I",
}


def tone(offset: float, n: int, noise_db: float = -60.0, seed: int = 0) -> np.ndarray:
    """exp(j 2 pi offset k) with noise of the given total power. offset is a fraction of fs."""
    rng = np.random.default_rng(seed)
    s = 10 ** (noise_db / 20) / np.sqrt(2)
    return np.exp(2j * np.pi * offset * np.arange(n)) + s * (rng.standard_normal(n) + 1j * rng.standard_normal(n))


def break_it(x: np.ndarray, fault: str) -> np.ndarray:
    """What memory holds when the design has this fault."""
    n = len(x) // BEAT * BEAT
    x = x[:n]
    if fault == "none":
        return x.copy()
    if fault == "mirrored":
        return np.conj(x)
    if fault == "half-band":
        return x * (-1.0) ** np.arange(n)
    if fault == "pair-swap":
        return x.reshape(-1, 2)[:, ::-1].ravel()
    if fault == "beat-reversed":
        return x.reshape(-1, BEAT)[:, ::-1].ravel()
    if fault == "iq-skew":
        return x.real + 1j * np.roll(x.imag, 1)
    raise ValueError(f"unknown fault {fault!r}; one of {', '.join(FAULTS)}")


def spectrum(x: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """(offset as a fraction of fs, dBFS) with a Blackman-Harris window, lowest frequency first."""
    n = len(x)
    k = 2 * np.pi * np.arange(n) / n
    w = 0.35875 - 0.48829 * np.cos(k) + 0.14128 * np.cos(2 * k) - 0.01168 * np.cos(3 * k)
    y = np.fft.fftshift(np.fft.fft(x * w)) / w.sum()
    return np.arange(-n // 2, n // 2) / n, 20 * np.log10(np.abs(y) + 1e-12)


def level_at(x: np.ndarray, offset: float) -> float:
    """The level in dBFS of the line at `offset`, which may lie outside -0.5 to 0.5."""
    f, y = spectrum(x)
    k = int(np.round(((offset + 0.5) % 1.0) * len(x))) % len(x)
    return float(max(y[(k + d) % len(x)] for d in range(-2, 3)))


def expected(fault: str, offset: float) -> dict[float, float]:
    """{offset: level in dB} of the lines a unit tone at `offset` makes, from the algebra on the page."""
    w = 2 * np.pi * offset
    db = lambda a: float(20 * np.log10(max(abs(a), 1e-12)))             # noqa: E731
    wrap = lambda f: float((f + 0.5) % 1.0 - 0.5)                       # noqa: E731
    if fault == "none":
        return {wrap(offset): 0.0}
    if fault == "mirrored":
        return {wrap(-offset): 0.0}
    if fault == "half-band":
        return {wrap(offset + 0.5): 0.0}
    if fault == "pair-swap":
        return {wrap(offset): db(np.cos(w)), wrap(offset + 0.5): db(np.sin(w))}
    if fault == "iq-skew":
        return {wrap(offset): db(np.cos(w / 2)), wrap(-offset): db(np.sin(w / 2))}
    if fault == "beat-reversed":
        c = np.exp(1j * w * (BEAT - 1 - 2 * np.arange(BEAT)))
        return {wrap(offset + k / BEAT): db(a) for k, a in enumerate(np.fft.fft(c) / BEAT)}
    raise ValueError(fault)


def diagnose(x: np.ndarray, offset: float, tolerance_db: float = 1.0) -> list[str]:
    """Which faults explain this capture of a tone known to be at `offset`? Usually exactly one."""
    level = max(level_at(x, offset + k / BEAT) for k in range(BEAT))
    level = max(level, *(level_at(x, -offset + k / BEAT) for k in range(BEAT)))
    hits = []
    for fault in FAULTS:
        lines = expected(fault, offset)
        top = max(lines.values())
        seen = {f: level_at(x, f) - level for f in lines}
        if all(abs(seen[f] - (want - top)) < tolerance_db for f, want in lines.items() if want - top > -40):
            loose = [f for f in (offset, -offset, offset + 0.5) if f not in lines
                     and min(abs((f - g + 0.5) % 1 - 0.5) for g in lines) > 4 / len(x)]
            if all(level_at(x, f) - level < -35 for f in loose):
                hits.append(fault)
    return hits


def phase_breaks(x: np.ndarray, threshold: float = 0.3) -> list[tuple[int, float]]:
    """Where a tone's phase jumps: [(sample, radians)]. Empty for a record with no samples missing.

    Take out the tone's own rotation and what is left should be a straight line."""
    step = np.angle(np.sum(x[1:] * np.conj(x[:-1])))            # average phase advance per sample
    left = np.unwrap(np.angle(x * np.exp(-1j * step * np.arange(len(x)))))
    m = 16                                                      # compare means, so noise does not count
    mean = np.convolve(left, np.ones(m) / m, "valid")
    jump = mean[m:] - mean[:-m]                                 # jump[k]: the m samples from k+m, less the m before
    drift = np.median(jump)
    out, k = [], 0
    while k < len(jump):
        if abs(jump[k] - drift) > threshold:
            stop = k
            while stop < len(jump) and abs(jump[stop] - drift) > threshold:
                stop += 1
            best = k + int(np.argmax(np.abs(jump[k:stop] - drift)))
            out.append((best + m, float(np.angle(np.exp(1j * (jump[best] - drift))))))
            k = stop + m
        else:
            k += 1
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--offset", type=float, default=40.0, help="tone, MHz from the centre (default 40)")
    ap.add_argument("--n", type=int, default=4096)
    args = ap.parse_args()
    off = args.offset / FS
    x = tone(off, args.n)
    print(f"a tone {args.offset:+.1f} MHz from the centre of a {FS} MHz band")
    for fault, what in FAULTS.items():
        y = break_it(x, fault)
        lines = sorted(expected(fault, off), key=lambda f: -level_at(y, f))
        text = ",  ".join(f"{f * FS:+7.1f} MHz {level_at(y, f):6.1f} dB" for f in lines if level_at(y, f) > -40)
        print(f"  {fault:13s} {text}\n{'':16s}{what}; diagnosed as: {', '.join(diagnose(y, off)) or 'nothing known'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
