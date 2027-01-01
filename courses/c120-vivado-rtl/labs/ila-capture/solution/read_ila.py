# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Three questions to ask every capture before you look for a bug in it."""
from __future__ import annotations

from capture import Capture


def constant_bits(cap: Capture) -> dict[str, list[int]]:
    """For each probe, which bits never change in the whole capture. Probes with none are left out."""
    out = {}
    for name, v in cap.probes.items():
        moved = 0
        for x in v:
            moved |= x ^ v[0]
        still = [b for b in range(cap.widths[name]) if not moved >> b & 1]
        if still:
            out[name] = still
    return out


def steps(cap: Capture, counter: str) -> set[int]:
    """By how much a counter moves from one sample to the next, as a set, standing still left out."""
    v, size = cap.probes[counter], 1 << cap.widths[counter]
    return {(b - a) % size for a, b in zip(v, v[1:])} - {0}


def latency(cap: Capture, address: str, data: str) -> int | None:
    """After how many samples does `data` show the word that `address` asked for?"""
    a, d = cap.probes[address], cap.probes[data]
    for lag in range(9):
        span = range(cap.trigger + lag, len(a))
        if all(d[i] == a[i - lag] for i in span):
            return lag
    return None
