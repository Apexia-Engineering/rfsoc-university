#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Run the same three flip-flops at many clock periods, once with a setup problem and once with a hold problem.

    python sweep.py

Needs Icarus Verilog. The first path is slow: 2.76 ns of logic and wire. The second
is fast, 0.04 ns, and its capture clock arrives 0.15 ns late.
"""
from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
TCQ, TSU, TH = 0.08, 0.03, 0.05                       # ns, as in rtl/two_ff.sv
PATHS = {"slow path": (2.76, 0.0), "fast path": (0.04, 0.15)}   # data delay, clock skew
PERIODS = [2.5, 2.7, 2.8, 2.86, 2.88, 3.0, 3.255, 5.0, 10.0, 100.0, 1000.0]


def setup_slack(period: float, data: float, skew: float) -> float:
    return period + skew - TSU - (TCQ + data)


def hold_slack(data: float, skew: float) -> float:
    return TCQ + data - skew - TH


def wrong_bits(period: float, data: float, skew: float) -> float:
    """Share of bits that come out wrong, in percent."""
    args = {"PERIOD_PS": period, "DATA_PS": data, "SKEW_PS": skew}
    with tempfile.TemporaryDirectory() as tmp:
        exe = f"{tmp}/sim.vvp"
        defs = [f"-Ptb_two_ff.{k}={round(v * 1000)}" for k, v in args.items()]
        subprocess.run(["iverilog", "-g2012", "-s", "tb_two_ff", *defs, "-o", exe, str(HERE / "rtl" / "two_ff.sv")], check=True)
        out = subprocess.run(["vvp", "-n", exe], check=True, capture_output=True, text=True).stdout.split()
    return 100.0 * int(out[0]) / int(out[1])


def main() -> int:
    for name, (data, skew) in PATHS.items():
        print(f"{name}: {data:.2f} ns of data delay, capture clock {skew:.2f} ns late, hold slack {hold_slack(data, skew):+.3f} ns")
        print("  period(ns)   clock(MHz)   setup slack(ns)   wrong bits")
        for p in PERIODS:
            print(f"  {p:10.3f}{1000 / p:13.1f}{setup_slack(p, data, skew):18.3f}{wrong_bits(p, data, skew):11.1f} %")
        print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
