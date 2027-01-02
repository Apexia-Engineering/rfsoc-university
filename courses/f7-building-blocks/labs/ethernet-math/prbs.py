#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""PRBS-31, the test pattern of fast links, and what "no errors" proves.

    python3 prbs.py                       a link with an error rate of 1e-5, checked
    python3 prbs.py --clean 1e-12 25.78125   how long to run error-free to claim 1e-12 at 25.78 Gb/s

The pattern follows x^31 + x^28 + 1: every bit is the exclusive-or of the bits 28 and 31 places
earlier. The checker uses the same rule on the received bits, so it needs no start value and no
alignment. One wrong bit breaks the rule three times: when it arrives, and 28 and 31 bits later.
"""
from __future__ import annotations

import argparse
import math

import numpy as np


def prbs31(n: int, seed: int = 0x7FFFFFFF) -> np.ndarray:
    """n bits of PRBS-31, as an array of 0 and 1."""
    out = np.empty(n + 31, dtype=np.uint8)
    out[:31] = [(seed >> i) & 1 for i in range(31)]
    at = 31
    while at < len(out):  # 28 bits at a time: none of them depends on another
        m = min(28, len(out) - at)
        out[at : at + m] = out[at - 31 : at - 31 + m] ^ out[at - 28 : at - 28 + m]
        at += m
    return out[31:]


def rule_breaks(bits: np.ndarray) -> int:
    """How often the received bits break the rule. For rare errors that is 3 per wrong bit."""
    return int(np.count_nonzero(bits[31:] ^ bits[:-31] ^ bits[3:-28]))


def ber_limit(bits: float, confidence: float = 0.95) -> float:
    """After `bits` bits with no error at all, the error rate is below this, at that confidence."""
    return -math.log(1 - confidence) / bits


def seconds_to_prove(ber: float, gbps: float, confidence: float = 0.95) -> float:
    """How long an error-free run must last before you may claim `ber`."""
    return -math.log(1 - confidence) / ber / (gbps * 1e9)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--clean", nargs=2, type=float, metavar=("BER", "GBPS"))
    args = ap.parse_args()
    if args.clean:
        ber, gbps = args.clean
        t = seconds_to_prove(ber, gbps)
        print(f"{-math.log(0.05) / ber:.2e} bits without an error, {t:.0f} s at {gbps} Gb/s, for 95 % confidence in {ber:g}")
        return
    rng = np.random.default_rng(14)
    bits = prbs31(4_000_000)
    wrong = rng.random(len(bits)) < 1e-5
    n = rule_breaks(bits ^ wrong)
    print(f"{len(bits)} bits, {wrong.sum()} flipped; the rule is broken {n} times, so {n / 3:.0f} wrong bits: BER {n / 3 / len(bits):.1e}")


if __name__ == "__main__":
    main()
