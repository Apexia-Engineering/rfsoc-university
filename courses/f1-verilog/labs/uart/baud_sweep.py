#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""How far may the two ends of a UART disagree about the baud rate?

    python3 baud_sweep.py                 the reference receiver, 16 clocks per bit, -7 % to +7 %
    python3 baud_sweep.py --rtl           your receiver
    python3 baud_sweep.py --step 0.25     a finer sweep

The error is the sender's baud rate compared with the receiver's: +2 means the sender is 2 % fast.
"""
from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

LAB = Path(__file__).resolve().parent
CLK_PS = 10_000


def limits(cpb: int) -> tuple[float, float]:
    """The error, in percent, that is safe for any byte with no gap between frames (module 12)."""
    late = 1 / cpb  # the start edge can be seen up to one clock late
    half = (cpb // 2) / cpb  # half a bit, rounded down to whole clocks
    shortest = (9 + half + late) / 10  # the sender's bit, as a fraction of ours
    longest = (9 + half) / 9
    return 100 * (1 / longest - 1), 100 * (1 / shortest - 1)


def build(receiver: Path, cpb: int) -> Path:
    out = LAB / "build" / f"baud-{receiver.parent.name}-{cpb}.vvp"
    out.parent.mkdir(exist_ok=True)
    subprocess.run(["iverilog", "-g2012", "-s", "tb_baud", f"-Ptb_baud.CLKS_PER_BIT={cpb}", "-o", str(out), str(LAB / "tb/tb_baud.sv"), str(receiver)], check=True)
    return out


def correct(sim: Path, cpb: int, error: float, gap_bits: float, count: int) -> tuple[int, int]:
    """Bytes that arrived as they were sent, and framing errors, out of `count`."""
    bit = cpb * CLK_PS / (1 + error / 100)
    args = [f"+bit_ps={round(bit)}", f"+gap_ps={round(gap_bits * bit)}", f"+bytes={count}"]
    text = subprocess.run(["vvp", "-n", str(sim), *args], capture_output=True, text=True, check=True).stdout
    events = [(k, int(t), int(v)) for k, t, v in (line.split() for line in text.splitlines() if line[:2] in ("S ", "R ", "E "))]
    sent = [(t, v) for k, t, v in events if k == "S"]
    good: set[int] = set()
    for k, t, v in events:
        if k == "R":  # which frame was being looked at 9.5 of our bits ago?
            start = t - 9.5 * cpb * CLK_PS - 2.5 * CLK_PS
            i = min(range(len(sent)), key=lambda j: abs(sent[j][0] - start))
            if sent[i][1] == v:
                good.add(i)
    return len(good), sum(k == "E" for k, _, _ in events)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rtl", action="store_true", help="use your receiver in rtl/")
    ap.add_argument("--cpb", type=int, default=16, help="clocks per bit")
    ap.add_argument("--bytes", type=int, default=200)
    ap.add_argument("--step", type=float, default=1.0)
    args = ap.parse_args()
    sim = build(LAB / ("rtl" if args.rtl else "solution") / "uart_rx.sv", args.cpb)
    low, high = limits(args.cpb)
    print(f"{args.bytes} random bytes at {args.cpb} clocks per bit. Calculated limits: {low:+.2f} % to {high:+.2f} %")
    print(f"{'sender':>8}   {'no gap':>14}   {'2 idle bits between':>20}")
    n = round(7 / args.step)
    for k in range(-n, n + 1):
        e = k * args.step
        (a, ea), (b, eb) = correct(sim, args.cpb, e, 0, args.bytes), correct(sim, args.cpb, e, 2, args.bytes)
        print(f"{e:+7.2f} %   {100 * a / args.bytes:5.1f} % right   {100 * b / args.bytes:11.1f} % right", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
