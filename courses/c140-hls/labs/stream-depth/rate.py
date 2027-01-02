#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""How fast remove_mean runs for each depth of the stream `late`, clock by clock.

    python3 rate.py                    a table of depths
    python3 rate.py --latency 30       average needs 30 clocks after its last sample
    python3 rate.py --depth 128        one depth, and how many samples ever waited at once
    python3 rate.py --pause 4          a loop over blocks around the loop over samples

Three processes, one sample per clock each when nothing is in the way. The threads in
tb_mean.cpp say whether the design stops. This says how fast it goes when it does not.
The latency of `average` is a guess you may change; the real one is in the tool's report.
`pause` is what `average` and `subtract` lose between two blocks: 0 for the code in src/, where each
is one loop, and a few clocks if an inner loop has to end and start again for every block.
"""
from __future__ import annotations

import argparse

BLOCK = 64


def run(depth: int, latency: int = 6, blocks: int = 40, pause: int = 0) -> tuple[float, int]:
    """(samples per clock once it has settled, most samples ever held in late). 0.0 if it stops for good.

    split writes both streams in the same clock, so it needs a free place in both."""
    early = late = most = 0           # how many samples each FIFO holds; early is 2 deep
    means: list[int] = []             # clock at which each mean can be read
    sent = taken = done = 0           # samples through split, average and subtract
    clock = idle = half = 0
    average_from = subtract_from = 0  # the clock from which each of them may work on its next block
    total = blocks * BLOCK
    while done < total:
        # Every process looks at the FIFOs as they were when the clock began.
        split = sent < total and early < 2 and late < depth
        average = early > 0 and clock >= average_from
        subtract = late > 0 and clock >= subtract_from and len(means) > done // BLOCK and means[done // BLOCK] <= clock
        if average:
            taken += 1
            if taken % BLOCK == 0:
                means.append(clock + latency)
                average_from = clock + 1 + pause
        sent, done = sent + split, done + subtract
        if subtract and done % BLOCK == 0:
            subtract_from = clock + 1 + pause
        early, late = early + split - average, late + split - subtract
        most = max(most, late)
        idle = 0 if split or average or subtract else idle + 1
        if idle > latency + pause + 2:
            return 0.0, most
        clock += 1
        if done == total // 2 and subtract:
            half = clock
    return total / 2 / (clock - half), most


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--latency", type=int, default=6)
    ap.add_argument("--depth", type=int)
    ap.add_argument("--pause", type=int, default=0, help="clocks lost between two blocks (default 0)")
    a = ap.parse_args()
    if a.depth:
        speed, most = run(a.depth, a.latency, pause=a.pause)
        print(f"depth {a.depth}    most held at once {most}    samples per clock {speed:.3f}")
        return
    print("depth of late   samples per clock")
    for d in (2, 32, 62, 63, 64, 66, 68, 70, 72, 80, 128):
        r, _ = run(d, a.latency, pause=a.pause)
        print(f"{d:>13}   " + (f"{r:.3f}" if r else "stops for good"))


if __name__ == "__main__":
    main()
