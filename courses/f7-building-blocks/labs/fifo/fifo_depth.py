# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""How deep does a FIFO need to be? Three questions, three sums, and a simulation to check them.

    python3 fifo_depth.py burst 1024 --write 307.2 --read 245.76       a burst, and a slower reader
    python3 fifo_depth.py stall 10 --write 307.2                       the reader stops for 10 us
    python3 fifo_depth.py drift 9.9 --write 245.76 --depth 4096        two clocks that do not agree

Rates are in millions of words a second. `burst` also runs the FIFO clock by clock.
"""
from __future__ import annotations

import argparse
import math


def burst_depth(words: int, write: float, read: float) -> int:
    """Words that pile up while `words` arrive at `write` and leave at `read`."""
    return 0 if read >= write else math.ceil(words * (1 - read / write) - 1e-9)


def stall_depth(us: float, write: float) -> int:
    """Words that arrive while the reader is stopped for `us` microseconds."""
    return math.ceil(us * write - 1e-9)


def drift_rate(ppm: float, write: float) -> float:
    """Words a second that a FIFO gains when its reader is `ppm` slower than its writer."""
    return ppm * write


def simulate(words: int, write: float, read: float, latency: int = 0) -> int:
    """Run a burst through an ideal FIFO, one write clock at a time. Returns the highest level.

    The reader takes a word on `read` out of every `write` clocks, evenly spread. `latency` is how
    many write clocks pass before it can see a new word, such as the synchronizers of an
    asynchronous FIFO.
    """
    written = taken = top = 0
    history: list[int] = []
    phase = 0.0
    while taken < words:
        written += written < words
        history.append(written)
        phase += read / write
        if phase >= 1 - 1e-9:
            phase -= 1
            seen = history[-1 - latency] if len(history) > latency else 0
            taken += seen > taken
        top = max(top, written - taken)
    return top


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="what", required=True)
    b = sub.add_parser("burst")
    b.add_argument("words", type=int)
    b.add_argument("--write", type=float, required=True)
    b.add_argument("--read", type=float, required=True)
    s = sub.add_parser("stall")
    s.add_argument("us", type=float)
    s.add_argument("--write", type=float, required=True)
    d = sub.add_parser("drift")
    d.add_argument("ppm", type=float)
    d.add_argument("--write", type=float, required=True)
    d.add_argument("--depth", type=int, required=True)
    args = ap.parse_args()
    if args.what == "burst":
        n = burst_depth(args.words, args.write, args.read)
        print(f"{args.words} words in at {args.write:g} M/s, out at {args.read:g} M/s")
        print(f"  by hand     {n} words pile up")
        print(f"  simulated   {simulate(args.words, args.write, args.read)} words at the highest point")
        print(f"  it drains in {n / args.read:.3g} us, so the next burst must leave that gap")
    elif args.what == "stall":
        print(f"a {args.us:g} us stall at {args.write:g} M/s needs {stall_depth(args.us, args.write)} words")
    else:
        r = drift_rate(args.ppm, args.write)
        t = args.depth / r
        nice = f"{t:.3g} s" if t < 120 else f"{t / 60:.3g} minutes" if t < 7200 else f"{t / 3600:.3g} hours"
        print(f"{args.ppm:g} ppm of {args.write:g} M/s is {r:.4g} words a second")
        print(f"  {args.depth} words fill in {nice}, and a deeper FIFO only makes the wait longer")


if __name__ == "__main__":
    main()
