# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""E1 module 6: what the four loopback measurements must show. NumPy only, so it runs anywhere.

    python3 verdict.py out/loopback.npz
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np


def edges(t: np.ndarray, size: np.ndarray) -> np.ndarray:
    """Times at which the magnitude crosses half of its plateau, by interpolation between samples."""
    half = np.median(size[size > size.max() / 2]) / 2
    i = np.nonzero((size[1:] > half) != (size[:-1] > half))[0]
    return t[i] + (half - size[i]) / (size[i + 1] - size[i]) * (t[i + 1] - t[i])


def clear_pulse(t: np.ndarray, size: np.ndarray) -> bool:
    """One step up, one step down, and quiet outside."""
    return len(edges(t, size)) == 2 and np.median(size[size > size.max() / 2]) > 5 * np.median(size[size < size.max() / 2])


def judge(d: dict[str, np.ndarray]) -> tuple[list[str], list[str]]:
    """(what was measured, what is wrong with it)"""
    facts, wrong = [], []
    length = float(d["length"])

    size = np.abs(d["trace"])
    e = edges(d["t"], size)
    if not clear_pulse(d["t"], size):
        return facts, [f"found {len(e)} edges where one pulse should give 2: no clear pulse in the window"]
    plateau, quiet = np.median(size[size > size.max() / 2]), size[d["t"] < e[0] - 0.02]
    facts.append(f"1. time of flight {e[0]:.3f} us, pulse length {e[1] - e[0]:.3f} us, height {plateau:.0f}, "
                 f"before it {np.median(quiet):.1f}")
    if abs(e[1] - e[0] - length) > 0.01:
        wrong.append(f"the pulse lasts {e[1] - e[0]:.3f} us and {length:.3f} us was asked for: "
                     f"ratio {(e[1] - e[0]) / length:.3f}, compare it with the ratios of the clocks")

    turn = np.angle(d["runs"] / d["runs"][0], deg=True)
    spread = float(np.ptp(turn))
    facts.append(f"2. phase over {len(turn)} runs spreads by {spread:.2f} degrees")
    if spread > 3:
        wrong.append("the phase changes from run to run: are pulse and readout matched to each other (ro_ch and gen_ch)?")

    g, y = d["gains"], np.abs(d["means"])
    low = g <= 0.4 * g.max()
    slope = float(np.sum(g[low] * y[low]) / np.sum(g[low] ** 2))
    bend = 20 * np.log10(y[-1] / (slope * g[-1]))
    facts.append(f"3. slope {slope:.0f} per unit of gain, at the top {bend:+.2f} dB from the straight line")
    if bend < -0.5:
        wrong.append(f"the top of the sweep is {-bend:.1f} dB low: something in the chain is clipping or compressing")
    elif bend > 0.5:
        wrong.append("the response grows faster than the gain: the low end is buried, or there is a second path")

    fit = np.polyfit(d["delays"], d["seen"], 1)
    off = d["seen"] - np.polyval(fit, d["delays"])
    facts.append(f"4. measured against programmed delay: slope {fit[0]:.4f}, scatter {1000 * np.std(off):.1f} ns")
    if abs(fit[0] - 1) > 0.003:
        wrong.append(f"delays come out {fit[0]:.3f} times too long: a time was counted in the wrong clock")
    return facts, wrong


def report(d: dict[str, np.ndarray]) -> int:
    facts, wrong = judge(d)
    print("\n".join(facts))
    for w in wrong:
        print("PROBLEM:", w)
    print("every measurement agrees with what was programmed" if not wrong else f"{len(wrong)} problem(s)")
    return bool(wrong)


if __name__ == "__main__":
    raise SystemExit(report(dict(np.load(Path(sys.argv[1] if len(sys.argv) > 1 else "out/loopback.npz")))))
