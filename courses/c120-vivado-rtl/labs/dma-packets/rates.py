#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Will the path to memory keep up? Peak rates, and how much a buffer must hold for one burst.

    python3 rates.py --source 2x128@307.2 --path 128@310 --burst 131072
    python3 rates.py --source 1x32@307.2 --path 128@300 --efficiency 0.9

A link is WIDTH@MHZ, or COUNTxWIDTH@MHZ for streams side by side. 1 GB/s is 1e9 bytes a second.
"""
from __future__ import annotations

import argparse
import re


def link(text: str) -> float:
    """Peak bytes per second of '2x128@307.2'."""
    m = re.fullmatch(r"(?:(\d+)x)?(\d+)@([\d.]+)", text)
    if not m:
        raise argparse.ArgumentTypeError(f"write a link as 128@310 or 2x128@307.2, not {text}")
    return int(m[1] or 1) * int(m[2]) / 8 * float(m[3]) * 1e6


def backlog(source: float, sink: float, burst: float) -> float:
    """Bytes that must wait somewhere while a burst arrives faster than it leaves."""
    return max(0.0, burst * (1 - sink / source))


def longest_burst(source: float, sink: float, buffer: float) -> float:
    """The longest burst, in bytes, that a buffer of this size can hide."""
    return float("inf") if sink >= source else buffer / (1 - sink / source)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--source", type=link, required=True)
    ap.add_argument("--path", type=link, required=True)
    ap.add_argument("--efficiency", type=float, default=1.0, help="share of the path's clocks that move data")
    ap.add_argument("--burst", type=float, help="bytes in one capture")
    args = ap.parse_args(argv)
    out = args.path * args.efficiency
    print(f"source {args.source / 1e9:.3f} GB/s, path {out / 1e9:.3f} GB/s"
          + (f" at {args.efficiency:.0%}" if args.efficiency < 1 else " at best"))
    if out >= args.source:
        print(f"keeps up for ever: the path is busy {args.source / out:.1%} of the time")
        return
    print(f"does not keep up: {(args.source - out) / 1e9:.3f} GB/s too much")
    if args.burst:
        print(f"a burst of {args.burst:.0f} bytes lasts {args.burst / args.source * 1e6:.2f} us "
              f"and needs {backlog(args.source, out, args.burst):.0f} bytes of buffer")


if __name__ == "__main__":
    main()
