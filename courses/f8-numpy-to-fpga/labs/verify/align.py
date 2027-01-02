# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Is it late, or is it wrong? Compare two outputs at several shifts.

    python3 align.py                     three made-up failures to practise on
    python3 align.py got.txt want.txt    your own, one integer per line

A latency mistake disappears at some other shift. A math bug is there at every
shift. A lost or extra sample matches at one shift before the accident and at
another after it, which the second table shows.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import f8lab  # noqa: E402


def mismatches(got: list[int], want: list[int], lag: int, start: int = 0, stop: int | None = None) -> tuple[int, int]:
    """How many of got[n + lag] differ from want[n], and how many pairs there were."""
    stop = len(want) if stop is None else stop
    pairs = [(got[n + lag], want[n]) for n in range(start, stop) if 0 <= n + lag < len(got)]
    return sum(g != w for g, w in pairs), len(pairs)


def best_lag(got: list[int], want: list[int], start: int = 0, stop: int | None = None, reach: int = 8) -> int:
    return min(range(-reach, reach + 1), key=lambda lag: (mismatches(got, want, lag, start, stop)[0], abs(lag)))


def report(title: str, got: list[int], want: list[int]) -> None:
    print(f"\n{title}: {len(got)} values, {len(want)} expected")
    lags = range(-3, 4)
    print("  shift         " + "".join(f"{lag:7d}" for lag in lags))
    print("  values wrong  " + "".join(f"{mismatches(got, want, lag)[0]:7d}" for lag in lags))
    step = max(1, len(want) // 6)
    blocks = range(0, len(want) - step + 1, step)
    print("  from output   " + "".join(f"{b:7d}" for b in blocks))
    print("  best shift    " + "".join(f"{best_lag(got, want, b, b + step):7d}" for b in blocks))


def demo() -> None:
    golden = f8lab.golden()
    x = f8lab.read_hex(f8lab.VECTORS / "x.hex", 16)[1523:1523 + 400]
    h = f8lab.read_hex(f8lab.VECTORS / "h.hex", 16)
    want = [int(v) for v in golden.fir_golden(x, h)]
    truncated = [int(v) for v in golden.saturate(golden.accumulate(x, h) >> 17, 16)]
    report("Case A", [0] + want[:-1], want)
    report("Case B", truncated, want)
    report("Case C", want[:210] + want[211:], want)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="*", type=Path)
    args = ap.parse_args()
    if len(args.files) == 2:
        got, want = ([int(v) for v in f.read_text(encoding="utf-8").split()] for f in args.files)
        report(args.files[0].name, got, want)
    else:
        demo()


if __name__ == "__main__":
    main()
