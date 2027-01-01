#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The wide tuner in NumPy, one sample at a time. What the C++ does to eight lanes at once must
give the same integers.

    python3 model.py                           what the filter does
    python3 model.py --taps src/wide_taps.h    write its taps for C++
    python3 model.py --vectors build/vectors   in.txt and expected.txt for Vitis HLS

Formats: samples Q1.15, oscillator and baseband Q2.16, taps Q1.17. Frequencies in MHz.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.append(str(Path(__file__).resolve().parents[1] / "tuner-kernels"))
import tuner_model as tuner  # noqa: E402

LANES = 8                       # complex samples per clock
CLOCK = 307.2                   # MHz
FS = LANES * CLOCK              # 2457.6 complex samples per microsecond
TAPS, HALF = 64, 32
CUTOFF = 130.0                  # MHz, the -6 dB point
KAISER = 5.65


def taps() -> np.ndarray:
    """64 symmetric taps in Q1.17 that sum to exactly 1."""
    k = np.arange(TAPS) - (TAPS - 1) / 2
    h = np.sinc(2 * CUTOFF / FS * k) * np.kaiser(TAPS, KAISER)
    t = np.floor(h / h.sum() * 2**17 + 0.5).astype(np.int64)
    left = 2**17 - int(t.sum())
    t[HALF - 1] += left // 2
    t[HALF] += left // 2
    return t


def tuning_word(mhz: float) -> int:
    return int(np.round(mhz / FS * 2**32)) % 2**32


def wide_tuner(i, q, step: int) -> tuple[np.ndarray, np.ndarray]:
    """Mix, filter, and keep the output that is due when the last lane of each clock has arrived."""
    bi, bq = tuner.mixer(np.asarray(i, np.int64), np.asarray(q, np.int64), *tuner.nco(step, len(i)))
    out = []
    for x in (bi, bq):
        full = np.convolve(x, taps())[: len(x)]
        out.append(tuner.clip(tuner.round_even_shift(full[LANES - 1 :: LANES], 17)))
    return out[0], out[1]


def tone(mhz: float, amp: float, count: int, noise: float = 0.0, seed: int = 1):
    return tuner.tone(mhz * tuner.FS / FS, amp, count, noise, seed)


def words(v: np.ndarray) -> list[str]:
    """Eight 16-bit samples as one 128-bit word in hex, the oldest in the lowest bits."""
    v = np.asarray(v, np.int64).reshape(-1, LANES) & 0xFFFF
    return ["".join(f"{s:04x}" for s in row[::-1]) for row in v]


def write_vectors(folder: Path, i, q, step: int) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "in.txt").write_text(f"{step}\n" + "".join(f"{a} {b}\n" for a, b in zip(words(i), words(q))), encoding="ascii")
    np.savetxt(folder / "expected.txt", np.column_stack(wide_tuner(i, q, step)), fmt="%d")
    return folder


def taps_header() -> str:
    t = taps()[:HALF]
    rows = [", ".join(f"{v}.0 / 131072" for v in t[r : r + 4]) for r in range(0, HALF, 4)]
    return ("// SPDX-FileCopyrightText: 2026 Apexia LLC\n// SPDX-License-Identifier: MIT\n//\n"
            "// Written by model.py --taps. Do not edit. Taps 0 to 31 of 64; the rest mirror them.\n"
            "#ifndef C140_WIDE_TAPS_H\n#define C140_WIDE_TAPS_H\n\n"
            f"const int WIDE_TAPS = {TAPS};\n#define WIDE_TAPS_LIST {{ \\\n  " + ", \\\n  ".join(rows) + " }\n\n#endif\n")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--taps", type=Path, metavar="FILE")
    ap.add_argument("--vectors", type=Path, metavar="FOLDER")
    args = ap.parse_args()
    if args.taps:
        args.taps.write_text(taps_header(), encoding="ascii")
    if args.vectors:
        write_vectors(args.vectors, *tone(420.0, 0.7, 8 * 512, noise=0.01), tuning_word(400.0))
    if not (args.taps or args.vectors):
        h = np.abs(np.fft.rfft(taps() / 2**17, 65536))
        mag, f = 20 * np.log10(h + 1e-12), np.arange(32769) * FS / 65536
        print(f"{TAPS} taps at {FS} MSPS, decimate by {LANES} to {CLOCK} MSPS")
        print(f"within 0.1 dB up to {f[mag > -0.1].max():.0f} MHz, below -60 dB from {f[mag > -60].max():.0f} MHz")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
