#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""What a wrong reference clock does to the numbers you read, and how to catch it.

    python3 clock_error.py                     the 4x2 plan with a 500 MHz reference by mistake
    python3 clock_error.py --reference 491.0   any other error
    python3 clock_error.py --seconds 0.0512    the sample rate from a timed capture of 16 million samples
"""
from __future__ import annotations

import argparse

REF, FS = 491.52, 4915.2            # MHz: what the software believes
DECIMATION = 16


def true_rate(reference: float, assumed_reference: float = REF, assumed_fs: float = FS) -> float:
    """A PLL multiplies what it is given. Its ratio was set for the assumed reference."""
    return assumed_fs * reference / assumed_reference


def reading(f_true: float, fs_true: float, fs_assumed: float = FS) -> float:
    """The frequency your axis shows for a tone that is really at f_true.

    The converter and its NCO count samples. Your axis turns samples into MHz with fs_assumed."""
    return f_true * fs_assumed / fs_true


def loopback_reading(f_set: float, fs_true: float) -> tuple[float, float]:
    """(what the DAC really sends, what the ADC reads) when both tiles share the wrong reference."""
    sent = f_set * fs_true / FS
    return sent, reading(sent, fs_true)


def rate_from_time(samples: int, seconds: float) -> float:
    """Complex samples per microsecond, MSPS, from how long a gap-free capture took."""
    return samples / seconds / 1e6


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--reference", type=float, default=500.0, help="MHz really arriving at the tiles")
    ap.add_argument("--tone", type=float, default=1300.0, help="MHz")
    ap.add_argument("--samples", type=int, default=16_000_000)
    ap.add_argument("--seconds", type=float, help="how long the capture of --samples took")
    args = ap.parse_args()
    if args.seconds:
        rate = rate_from_time(args.samples, args.seconds)
        print(f"{args.samples} samples in {args.seconds * 1e3:.2f} ms: {rate:.1f} MSPS, "
              f"so the ADC runs at {rate * DECIMATION:.0f} MSPS ({(rate * DECIMATION / FS - 1) * 100:+.1f} %)")
        return 0
    fs = true_rate(args.reference)
    sent, back = loopback_reading(args.tone, fs)
    print(f"reference {args.reference} MHz instead of {REF}: the converters run at {fs:.1f} MSPS")
    print(f"  loopback, DAC set to {args.tone:.1f} MHz:   it really sends {sent:.2f} MHz, and the capture reads {back:.2f} MHz")
    print(f"  signal generator at {args.tone:.1f} MHz:   the capture reads {reading(args.tone, fs):.2f} MHz")
    n = args.samples
    print(f"  {n} samples take {n / (fs / DECIMATION) / 1e3:.2f} ms instead of {n / (FS / DECIMATION) / 1e3:.2f} ms")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
