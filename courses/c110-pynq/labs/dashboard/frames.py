#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Is the display live, or is it drawing the same frame again and again?

    python3 frames.py          four displays that look frozen, judged

Noise never repeats. Two records of a live input differ in most of their words, even when the plot
looks the same, so compare the raw words and not the picture.
"""
from __future__ import annotations

import zlib

import numpy as np

DB_PER_NEPER = 10 / np.log(10)              # 4.343: what a small relative power error is in dB


def expected_change_db(averages: int) -> float:
    """RMS difference, in dB, of one noise bin between two independent averages of M frames.
    Each has a scatter of 4.34 / sqrt(M) dB, and the difference of two has sqrt(2) times that.
    Good for M of about 16 and up; a single frame scatters more, 5.6 dB."""
    return float(np.sqrt(2) * DB_PER_NEPER / np.sqrt(averages))


class FrameWatch:
    """Feed it each frame's raw words (integers, before any scaling). It counts the repeats."""

    def __init__(self):
        self.seen = self.repeats = self.run = 0
        self._last = None

    def check(self, words) -> bool:
        """True if this frame is new."""
        mark = zlib.crc32(np.ascontiguousarray(words).tobytes())
        new = mark != self._last
        self._last = mark
        self.seen += 1
        self.run = 0 if new else self.run + 1
        self.repeats += not new
        return new

    def __str__(self) -> str:
        return f"{self.seen} frames, {self.repeats} repeated" + (f", stuck for the last {self.run}" if self.run else "")


def verdict(a_words, b_words, averages: int) -> str:
    """Two frames that look the same: live or stuck?"""
    a, b = np.asarray(a_words), np.asarray(b_words)
    same = float(np.mean(a == b))
    if same == 1.0:
        return "STUCK: every word is the same"
    with np.errstate(divide="ignore", invalid="ignore"):
        d = 10 * np.log10(a.astype(float) / b.astype(float))
    rms = float(np.sqrt(np.mean(d[np.isfinite(d)] ** 2)))
    want = expected_change_db(averages)
    if same > 0.05:
        return f"PARTLY OLD: {100 * same:.0f} % of the words did not change"
    if rms < want / 2:
        return f"SUSPECT: bins move {rms:.3f} dB rms, {averages} averages of noise should move {want:.3f} dB"
    return f"live: bins move {rms:.3f} dB rms, and {averages} averages of noise should move {want:.3f} dB"


def noise_average(rng, averages: int, bins: int = 4096) -> np.ndarray:
    """Averaged power of `averages` frames of white noise, as integers, the way the core holds it."""
    return np.round(rng.gamma(averages, 1.0 / averages, bins) * 2**30).astype(np.uint64)


def main() -> None:
    rng = np.random.default_rng(11)
    first, second = noise_average(rng, 1024), noise_average(rng, 1024)
    half = np.concatenate([second[:2048], first[2048:]])
    overlap = np.round(0.99 * first + 0.01 * noise_average(rng, 1024)).astype(np.uint64)
    for name, b in (("the next 1024 averages", second), ("the same buffer again", first),
                    ("half the buffer is old", half), ("99 % of the average is old frames", overlap)):
        print(f"{name:36s}{verdict(first, b, 1024)}")


if __name__ == "__main__":
    main()
