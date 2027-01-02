# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Print what each register holds, clock by clock, as the filter runs.

    python3 show_cycles.py                 the reference filter
    python3 show_cycles.py --work          your version in work/stream.py
    python3 show_cycles.py 8 8 8 0 0 0     your own samples
"""
from __future__ import annotations

import argparse
from pathlib import Path

import importlib.util


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("x", nargs="*", type=int, default=[4, 8, 12, 0, 0, 0], help="input samples")
    ap.add_argument("--work", action="store_true", help="use work/stream.py")
    args = ap.parse_args()
    path = Path(__file__).resolve().parent / ("work" if args.work else "solution") / "stream.py"
    spec = importlib.util.spec_from_file_location("stream", path)
    stream = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(stream)

    f = stream.Smooth3()
    print("clock    x   d1   d2    y")
    for n, x in enumerate(args.x or [4, 8, 12, 0, 0, 0]):
        d1, d2 = f.d1, f.d2
        y = f.step(x)
        print(f"{n:5d} {x:4d} {d1:4d} {d2:4d} {y:4d}")


if __name__ == "__main__":
    main()
