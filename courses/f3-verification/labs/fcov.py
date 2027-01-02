# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Functional coverage in a few lines of Python: which cases did the stimulus really reach?

    size = Point("size", lambda n: "one" if n == 1 else "max" if n == 256 else "other",
                 bins=["one", "other", "max"])
    wait = Point("wait", lambda w: "yes" if w else "no", bins=["no", "yes"])
    cov = Coverage(size, wait, Cross(size, wait))

    cov.sample(size=12, wait=True)       once per transaction, with what really happened
    print(cov.report())                  every bin with its count, holes marked
    assert cov.percent() == 100, cov.holes()

A Point sorts one value into named bins. A Cross counts every combination of bins of several points.
Coverage says only that a case happened. It never says that the answer was right: that is the
scoreboard's job, and coverage without a scoreboard proves nothing at all.
"""
from __future__ import annotations

from collections import Counter
from itertools import product


class Point:
    """One thing worth knowing about a transaction, sorted into named bins."""

    def __init__(self, name: str, classify, bins: list[str], goal: int = 1):
        self.name, self.classify, self.bins, self.goal = name, classify, list(bins), goal
        self.hits: Counter = Counter()

    def bin_of(self, values: dict) -> str | None:
        return self.classify(values[self.name])

    def sample(self, values: dict) -> None:
        b = self.bin_of(values)
        assert b is None or b in self.bins, f"{self.name}: {values[self.name]!r} fell into {b!r}, which is not a bin"
        if b is not None:                # None means: not interesting, do not count it
            self.hits[b] += 1

    def holes(self) -> list:
        return [b for b in self.bins if self.hits[b] < self.goal]


class Cross:
    """Every combination of the bins of two or more points. `ignore` names combinations that cannot happen."""

    def __init__(self, *points: Point, goal: int = 1, ignore=lambda *bins: False):
        self.name = " x ".join(p.name for p in points)
        self.points, self.goal = points, goal
        self.bins = [c for c in product(*(p.bins for p in points)) if not ignore(*c)]
        self.hits: Counter = Counter()

    def sample(self, values: dict) -> None:
        combo = tuple(p.bin_of(values) for p in self.points)
        if None not in combo:
            self.hits[combo] += 1

    def holes(self) -> list:
        return [b for b in self.bins if self.hits[b] < self.goal]


class Coverage:
    """A set of points and crosses, sampled together."""

    def __init__(self, *items: Point | Cross):
        self.items, self.samples = items, 0

    def sample(self, **values) -> None:
        self.samples += 1
        for item in self.items:
            item.sample(values)

    def percent(self) -> float:
        total = sum(len(i.bins) for i in self.items)
        return 100.0 * (total - sum(len(i.holes()) for i in self.items)) / total

    def holes(self, most: int = 5) -> str:
        found = [f"{i.name}: {b if isinstance(b, str) else ' & '.join(b)}" for i in self.items for b in i.holes()]
        more = f" and {len(found) - most} more" if len(found) > most else ""
        return f"{len(found)} bins never hit: " + "; ".join(found[:most]) + more if found else "no holes"

    def report(self, most: int = 12) -> str:
        """A table of counts. Items with more than `most` bins are summed up in one line."""
        lines = [f"coverage {self.percent():.1f} % after {self.samples} samples"]
        for i in self.items:
            lines.append(f"  {i.name}: {len(i.bins) - len(i.holes())} of {len(i.bins)} bins")
            if len(i.bins) <= most:
                for b in i.bins:
                    label = b if isinstance(b, str) else " & ".join(b)
                    lines.append(f"    {label:<24}{i.hits[b]:>8}{'   HOLE' if i.hits[b] < i.goal else ''}")
        return "\n".join(lines)
