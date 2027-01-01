#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Design one channel filter, show what word length does to it, and freeze its test vectors.

    python3 design_fir.py             the spec, checked at several coefficient word lengths
    python3 design_fir.py --freeze    write vectors/: coefficients, stimulus, expected output, manifest
    python3 design_fir.py --evidence  the numbers in the lesson's gut checks: one rounding, and a test that proves little

Spec: 307.2 MSPS, pass 0 to 61.44 MHz within +-0.05 dB, stop from 76.8 MHz by at least 70 dB.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from scipy import signal

FS, F_PASS, F_STOP = 307.2, 61.44, 76.8       # MHz
RIPPLE_DB, STOP_DB = 0.05, 70.0
TAPS, STOP_WEIGHT = 65, 20
COEF_W, COEF_FRAC = 18, 18                    # the largest tap is 0.44, so 18 fraction bits still fit 18 bits
X_W = Y_W = 16                                # Q1.15 in, Q1.15 out
SHIFT = COEF_FRAC                             # input and output have the same 15 fraction bits
SEED = 8
VECTORS = Path(__file__).resolve().parent / "vectors"


def design() -> np.ndarray:
    return signal.remez(TAPS, [0, F_PASS, F_STOP, FS / 2], [1, 0], weight=[1, STOP_WEIGHT], fs=FS)


def quantize(h: np.ndarray, width: int, frac: int) -> np.ndarray:
    """Round to integers with `frac` fraction bits. Refuses to clip: a clipped tap is a broken filter."""
    q = np.rint(h * 2.0**frac).astype(np.int64)
    if np.abs(q).max() > 2 ** (width - 1) - 1:
        raise ValueError(f"the largest tap needs more than {width} bits with {frac} fraction bits")
    return q


def measure(h: np.ndarray) -> tuple[float, float, float]:
    """(lowest passband gain, highest passband gain, highest stopband gain), in dB."""
    f = np.linspace(0, FS / 2, 8001)
    g = 20 * np.log10(np.abs(signal.freqz(h, worN=f, fs=FS)[1]) + 1e-12)
    return g[f <= F_PASS].min(), g[f <= F_PASS].max(), g[f >= F_STOP].max()


def verdict(h: np.ndarray) -> str:
    lo, hi, stop = measure(h)
    ok = lo >= -RIPPLE_DB and hi <= RIPPLE_DB and stop <= -STOP_DB
    return f"passband {lo:+.3f} to {hi:+.3f} dB   stopband {stop:6.1f} dB   {'meets the spec' if ok else 'FAILS'}"


def stimulus(h: np.ndarray) -> np.ndarray:
    """Short, and aimed: every part can catch a mistake the others miss."""
    rng = np.random.default_rng(SEED)
    hi, lo = 2 ** (X_W - 1) - 1, -(2 ** (X_W - 1))
    quiet = np.zeros(TAPS, dtype=np.int64)
    worst = np.where(h[::-1] >= 0, hi, lo)                     # every product has the same sign
    return np.concatenate([
        [lo], quiet,                                           # impulse: reads out every coefficient
        worst, quiet, np.where(h[::-1] >= 0, lo, hi), quiet,   # the largest outputs, both signs
        np.full(TAPS, hi), quiet,                              # a step: the gain at DC
        rng.integers(lo, hi + 1, 300),                         # random, full range
        np.rint(0.9 * hi * np.cos(2 * np.pi * 60.0 / FS * np.arange(200))).astype(np.int64),
        quiet,
    ]).astype(np.int64)


def reference(x: np.ndarray, h: np.ndarray) -> np.ndarray:
    """The definition, one Python integer at a time. Slow, obvious, and written without NumPy tricks."""
    out = []
    for n in range(len(x)):
        acc = sum(int(h[k]) * int(x[n - k]) for k in range(len(h)) if n - k >= 0)
        y = (acc + (1 << (SHIFT - 1))) >> SHIFT                # add half an output step, then cut
        out.append(max(-(1 << (Y_W - 1)), min((1 << (Y_W - 1)) - 1, y)))
    return np.array(out, dtype=np.int64)


def to_hex(values: np.ndarray, width: int) -> str:
    return "\n".join(f"{int(v) & ((1 << width) - 1):0{(width + 3) // 4}x}" for v in values) + "\n"


def from_hex(path: Path, width: int) -> np.ndarray:
    raw = np.array([int(w, 16) for w in path.read_text().split()], dtype=np.int64)
    return np.where(raw >= 1 << (width - 1), raw - (1 << width), raw)


def build() -> dict[str, str]:
    """Every file in vectors/, as text. The same bytes on every run."""
    h = quantize(design(), COEF_W, COEF_FRAC)
    x = stimulus(h)
    files = {"coefs.mem": to_hex(h[: TAPS // 2 + 1], COEF_W), "stim.mem": to_hex(x, X_W), "expected.mem": to_hex(reference(x, h), Y_W)}
    manifest = {
        "spec": {"fs_mhz": FS, "pass_mhz": F_PASS, "stop_mhz": F_STOP, "ripple_db": RIPPLE_DB, "stop_db": STOP_DB},
        "formats": {"x": "Q1.15", "coef": "18 bits, 18 fraction", "y": "Q1.15, half up, saturated"},
        "taps": TAPS,
        "seed": SEED,
        "sha256": {name: hashlib.sha256(text.encode()).hexdigest() for name, text in files.items()},
    }
    return {**files, "manifest.json": json.dumps(manifest, indent=2) + "\n"}


def evidence() -> None:
    h = quantize(design(), COEF_W, COEF_FRAC)
    half, top = 1 << (SHIFT - 1), 2 ** (Y_W - 1)
    x = np.rint(0.9 * top * np.cos(2 * np.pi * 40.0 / FS * np.arange(20000))).astype(np.int64)
    exact = np.convolve(x, h)[1200 : len(x)]
    err = ((exact + half) >> SHIFT) - exact / 2.0**SHIFT
    print(f"40 MHz tone, samples {len(err)}   error rms {np.sqrt(np.mean(err**2)):.3f}   "
          f"mean {round(float(err.mean()), 3) + 0.0:.3f}   largest {np.abs(err).max():.3f}")
    for size in (top // 10, top):
        x = np.random.default_rng(1).integers(-size, size + (size < top), 10000)
        y = (np.convolve(x, h)[: len(x)] + half) >> SHIFT
        wrapped = (y + top) % (2 * top) - top                  # a model that forgets to saturate
        bad = int(np.sum(wrapped != np.clip(y, -top, top - 1)))
        print(f"{len(x)} random samples, largest input {np.abs(x).max()}, largest sum {np.abs(y).max()}: {bad} mismatches")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--freeze", action="store_true")
    ap.add_argument("--evidence", action="store_true")
    args = ap.parse_args()
    if args.evidence:
        evidence()
        return
    if args.freeze:
        VECTORS.mkdir(exist_ok=True)
        for name, text in build().items():
            (VECTORS / name).write_text(text)
            print(f"wrote vectors/{name}")
        return
    h = design()
    print(f"{TAPS} taps, largest {h.max():.3f}, sum of magnitudes {np.abs(h).sum():.3f}")
    print(f"floating point           {verdict(h)}")
    for width, frac in ((12, 11), (12, 12), (14, 14), (16, 15), (16, 16), (18, 18)):
        print(f"{width} bits, {frac} fraction     {verdict(quantize(h, width, frac) / 2.0**frac)}")


if __name__ == "__main__":
    main()
