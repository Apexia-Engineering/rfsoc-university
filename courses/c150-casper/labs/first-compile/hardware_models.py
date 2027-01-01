#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Two small models of hardware that is nearly right.

    python3 hardware_models.py late        an adder whose carry arrives too late
    python3 hardware_models.py torn        reading a counter while it counts

The delays are round numbers chosen for the model. They are not measurements of an RFSoC.
"""
from __future__ import annotations

import sys

import numpy as np

T_NS = 1e3 / 245.76             # one clock period, 4.069 ns


# ---- 1. an adder that misses timing ----
def longest_carry(a: np.ndarray, b: np.ndarray, bits: int = 32) -> np.ndarray:
    """Over how many bits the longest carry of a + b travels."""
    a, b = np.asarray(a, np.uint64), np.asarray(b, np.uint64)
    run, longest = np.zeros(np.shape(a), np.int64), np.zeros(np.shape(a), np.int64)
    for i in range(bits):
        x, y = (a >> np.uint64(i)) & np.uint64(1), (b >> np.uint64(i)) & np.uint64(1)
        run = np.where((x & y) == 1, 1, np.where(((x ^ y) == 1) & (run > 0), run + 1, 0))
        longest = np.maximum(longest, run)
    return longest


def late_sum(a, b, slack_ns: float, per_bit_ns: float = 0.05, bits: int = 32) -> np.ndarray:
    """What the register holds if the WORST carry (all bits) misses the clock edge by -slack_ns.

    A carry that travels too far has not arrived: the sum bits beyond that distance miss it.
    """
    reach = bits - 1 - (int(np.ceil(-slack_ns / per_bit_ns)) if slack_ns < 0 else 0)
    a, b = np.atleast_1d(np.asarray(a, np.uint64)), np.atleast_1d(np.asarray(b, np.uint64))
    run, out, carry = np.zeros(a.shape, np.int64), np.zeros(a.shape, np.uint64), np.zeros(a.shape, np.uint64)
    for i in range(bits):
        x, y = (a >> np.uint64(i)) & np.uint64(1), (b >> np.uint64(i)) & np.uint64(1)
        arrived = np.where(run <= reach, carry, 0).astype(np.uint64)
        out |= (x ^ y ^ arrived) << np.uint64(i)
        carry = (x & y) | (carry & (x ^ y))
        run = np.where((x & y) == 1, 1, np.where(carry == 1, run + 1, 0))
    return out


# ---- 2. a running counter, read from another clock ----
def torn_reads(n: int, skew_ns: float = 1.0, bits: int = 32, seed: int = 1, t_ns: float = T_NS) -> np.ndarray:
    """Errors of n reads at random moments. Each bit of the counter reaches the reading flip-flop with a delay of its own."""
    rng = np.random.default_rng(seed)
    count = rng.integers(1, 1 << bits, n, dtype=np.uint64)           # the value from this clock on; before it, count - 1
    at = rng.uniform(0, t_ns, n)                                     # the moment of the read, after the edge
    delay = rng.uniform(0, skew_ns, bits)
    old, seen = count - np.uint64(1), np.zeros(n, np.uint64)
    for i in range(bits):
        word = np.where(at >= delay[i], count, old)
        seen |= word & (np.uint64(1) << np.uint64(i))
    nearest = np.where(at >= skew_ns / 2, count, old)
    return np.where((seen == count) | (seen == old), 0, seen.astype(np.int64) - nearest.astype(np.int64))


def main() -> None:
    what = sys.argv[1] if len(sys.argv) > 1 else ""
    if what == "late":
        slack = -0.2
        rng = np.random.default_rng(0)
        a, b = (rng.integers(0, 1 << 32, 1_000_000, dtype=np.uint64) for _ in range(2))
        mask = np.uint64(0xFFFFFFFF)
        wrong = int((late_sum(a, b, slack) != ((a + b) & mask)).sum())
        print(f"worst setup slack {slack} ns")
        print(f"15 + 35 = {int(late_sum(15, 35, slack)[0])}")
        print(f"1,000,000 random pairs: {wrong} wrong, longest carry {int(longest_carry(a, b).max())} bits")
        print(f"0xffffffff + 1 = {int(late_sum(0xFFFFFFFF, 1, slack)[0]):#010x}, should be 0x00000000")
    elif what == "torn":
        err = torn_reads(10_000_000)
        big = np.sort(np.abs(err[np.abs(err) >= 1 << 16]))[::-1]
        print(f"10,000,000 reads, 1 ns between the fastest and the slowest bit, {T_NS:.3f} ns clock")
        print(f"torn: {100 * np.mean(err != 0):.1f} %, off by more than 100: {int((np.abs(err) > 100).sum())}, off by more than 65,536: {len(big)}")
        print("the worst:", ", ".join(f"{int(v):,}" for v in big[:5]))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
