#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""How long a chain of loops takes, one after the other and in a DATAFLOW region, in clock cycles.

    python3 dataflow_time.py                          the three-loop example of 140 module 13
    python3 dataflow_time.py --trips 1024 --calls 1 --ii 1 1 4

A model, not Vitis HLS: it knows iteration latency, II, trip count and the channel between the loops,
and nothing else. Channels:
    fifo    the next loop may take a value one clock after it was written. Depth 2 unless you say more
    pipo    a pair of buffers that change places: the next loop starts when a whole block is written
Real numbers come from co-simulation. Use this to know which numbers to expect.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass

GAP = 1                         # clocks between the end of one call of a loop and its next start


@dataclass(frozen=True)
class Loop:
    trips: int
    ii: int = 1
    depth: int = 10             # clocks from reading a value to writing its result

    @property
    def cycles(self) -> int:
        return (self.trips - 1) * self.ii + self.depth


def sequential(loops: list[Loop], calls: int = 1) -> int:
    """No pragma: each loop waits for the one before, each call for the one before."""
    return calls * (sum(x.cycles for x in loops) + GAP * len(loops)) - GAP


def fused(loops: list[Loop], calls: int = 1) -> int:
    """All the work in the body of a single pipelined loop."""
    one = Loop(loops[0].trips, max(x.ii for x in loops), sum(x.depth for x in loops))
    return calls * (one.cycles + GAP) - GAP


def pipo(loops: list[Loop], calls: int = 1) -> int:
    """A loop starts on a block when that block is complete and when its own output has a free bank."""
    start = [[0] * calls for _ in loops]
    end = [[0] * calls for _ in loops]
    for c in range(calls):
        for s, x in enumerate(loops):
            ready = [0]
            if s:
                ready.append(end[s - 1][c] + GAP)
            if c:
                ready.append(end[s][c - 1] + GAP)
            if c > 1 and s + 1 < len(loops):
                ready.append(end[s + 1][c - 2] + GAP)
            start[s][c] = max(ready)
            end[s][c] = start[s][c] + x.cycles
    return end[-1][-1]


def fifo(loops: list[Loop], calls: int = 1, depth: int = 2) -> int:
    """Every value moves on as soon as it exists, unless the next FIFO is full."""
    n, last = loops[0].trips, len(loops) - 1
    if any(x.trips != n for x in loops):
        raise ValueError("the loops must pass the same number of values")
    total = n * calls
    begin = [[0] * total for _ in loops]
    for k in range(total):                                  # the k-th value, through all loops in turn
        for s, x in enumerate(loops):
            ready = [0]
            if s:
                ready.append(begin[s - 1][k] + loops[s - 1].depth + 1)
            if k:
                ready.append(begin[s][k - 1] + x.ii + (GAP if k % n == 0 else 0))
            # Its result needs a place: value k - depth - (what the pipeline itself holds) must have left.
            room = k - depth - (x.depth + x.ii - 1) // x.ii
            if s < last and room >= 0:
                ready.append(begin[s + 1][room] + 1)
            begin[s][k] = max(ready)
    return begin[last][-1] + loops[last].depth


def table(loops: list[Loop], calls: list[int]) -> list[tuple]:
    return [(c, sequential(loops, c), fused(loops, c), pipo(loops, c), fifo(loops, c)) for c in calls]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--trips", type=int, default=1024)
    ap.add_argument("--ii", type=int, nargs="+", default=[1, 1, 1])
    ap.add_argument("--depth", type=int, default=10)
    ap.add_argument("--calls", type=int, nargs="+", default=[1, 100])
    args = ap.parse_args()
    loops = [Loop(args.trips, ii, args.depth) for ii in args.ii]
    print(f"{len(loops)} loops of {args.trips} turns, II {args.ii}, clock cycles (a model, not a tool report)")
    print(f"{'calls':>6}{'three loops':>14}{'one fused loop':>17}{'dataflow, pipo':>17}{'dataflow, fifo':>17}".replace("three", str(len(loops)).rjust(5)))
    for c, a, b, d, e in table(loops, args.calls):
        print(f"{c:6}{a:14}{b:17}{d:17}{e:17}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
