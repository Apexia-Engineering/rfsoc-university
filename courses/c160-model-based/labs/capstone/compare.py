#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Is a spectrum close enough to the golden model's, when it rounds in different places?

    python3 compare.py --write vectors      the input samples and the golden answer
    python3 compare.py vectors/p_matlab.txt judge a file of averaged powers, bin 0 first

Two correct fixed-point chains do not agree bit for bit unless they round in the same places. They
must agree on what the instrument is for: where the tone is, how strong it is, and where the
floor lies. The limits are about ten times what a real HDL Coder FFT showed (real_chain.py), and
a hundredth of a decibel for the tone, which showed no difference at all.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "capstone/model"))
import spectrum_model as sm  # noqa: E402

AVG_LOG2 = 2
TONES = [(1300.0, 0.25), (1290.0, 0.0005)]
PEAK_DB, STRONG_DB, FLOOR_DB = 0.01, 0.4, 0.2


def judge(golden: np.ndarray, got: np.ndarray) -> list[tuple[bool, str]]:
    """Both are averaged power words, uint64, bin 0 first. One (ok, sentence) per check."""
    n = len(golden)
    if len(got) != n:
        return [(False, f"{len(got)} bins, expected {n}")]
    want, have = sm.to_dbfs(golden), sm.to_dbfs(got)
    k = sm.peak_bin(golden)
    out = [(sm.peak_bin(got) == k, f"peak in bin {sm.peak_bin(got)}, expected {k}")]
    out.append((abs(have[k] - want[k]) <= PEAK_DB,
                f"level there {have[k]:.3f} dBFS, {have[k] - want[k]:+.4f} dB from the model"))
    median = np.median(want)
    strong = want > median + 20
    worst = float(np.max(np.abs(have - want)[strong]))
    out.append((worst <= STRONG_DB, f"{strong.sum()} bins stand 20 dB or more above the noise: worst {worst:.3f} dB off"))
    rest = ~strong
    floor = [10 * np.log10(np.mean(10 ** (v[rest] / 10))) for v in (want, have)]
    out.append((abs(floor[1] - floor[0]) <= FLOOR_DB,
                f"floor {floor[1]:.2f} dBFS per bin, {floor[1] - floor[0]:+.3f} dB from the model"))
    zeros = int(np.count_nonzero(np.asarray(got) == 0))
    out.append((zeros <= n // 100, f"{zeros} bins read exactly zero"))
    return out


def report(checks: list[tuple[bool, str]]) -> int:
    for ok, text in checks:
        print(f"{'ok  ' if ok else 'FAIL'}  {text}")
    return 0 if all(ok for ok, _ in checks) else 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("file", nargs="?", type=Path)
    ap.add_argument("--write", type=Path, metavar="FOLDER")
    a = ap.parse_args(argv)
    i, q = sm.simulate(TONES, sm.NFFT << AVG_LOG2)
    golden = sm.measure(i, q, AVG_LOG2)
    if a.write:
        a.write.mkdir(exist_ok=True)
        np.savetxt(a.write / "iq.txt", np.column_stack([i, q]), fmt="%d")
        np.savetxt(a.write / "p_golden.txt", golden, fmt="%d")
        print(f"{len(i)} samples in {a.write}/iq.txt, {len(golden)} powers in {a.write}/p_golden.txt")
        return 0
    if not a.file:
        ap.error("give a file, or --write FOLDER")
    return report(judge(golden, np.loadtxt(a.file, dtype=np.uint64)))


if __name__ == "__main__":
    raise SystemExit(main())
