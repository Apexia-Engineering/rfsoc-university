#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Send a complex tone as numbered UDP packets, and lose or swap some on purpose.

    python3 sender.py --packets 5000 --mbps 200 --lose 0.001 --swap 0.001

The packets carry the same stream header as the packetizer in ../packetizer. 230 module 6.
"""
from __future__ import annotations

import argparse
import random
import socket
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import framing  # noqa: E402

TONE = 0.1234                            # cycles per sample


def samples(start: int, count: int) -> bytes:
    """16-bit I and Q, oldest first, little-endian: a half-scale tone that never jumps."""
    z = 16384 * np.exp(2j * np.pi * ((TONE * np.arange(start, start + count)) % 1))
    return np.stack([z.real, z.imag], axis=1).round().astype("<i2").tobytes()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=60000)
    ap.add_argument("--packets", type=int, default=5000)
    ap.add_argument("--bytes", type=int, default=8192, help="sample bytes in a packet")
    ap.add_argument("--mbps", type=float, default=200.0, help="sample rate to aim at, Mb/s; 0 means flat out")
    ap.add_argument("--lose", type=float, default=0.0, help="chance that a packet is not sent")
    ap.add_argument("--swap", type=float, default=0.0, help="chance that a packet goes out after the next one")
    ap.add_argument("--seed", type=int, default=230)
    a = ap.parse_args()

    rng = random.Random(a.seed)
    per_packet = a.bytes // 4
    period = a.bytes * 8 / (a.mbps * 1e6) if a.mbps else 0.0
    # Build everything first, so the send loop measures the network path and not NumPy.
    packets = [framing.stream_header(n, n * per_packet) + samples(n * per_packet, per_packet) for n in range(a.packets)]
    order, lost, swapped = [], 0, 0
    for n in range(a.packets):
        if rng.random() < a.lose:
            lost += 1
        else:
            order.append(n)
    i = 0
    while i < len(order) - 1:
        if rng.random() < a.swap:
            order[i], order[i + 1] = order[i + 1], order[i]
            swapped += 1
            i += 1
        i += 1

    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    start = time.perf_counter()
    for count, n in enumerate(order):
        while period and time.perf_counter() - start < count * period:
            pass                         # a busy wait: sleep() is far too coarse
        s.sendto(packets[n], (a.host, a.port))
    took = time.perf_counter() - start
    print(f"sent {len(order)} of {a.packets} packets in {took:.2f} s: {len(order) * a.bytes * 8 / took / 1e6:.0f} Mb/s of samples; "
          f"{lost} held back, {swapped} swapped")


if __name__ == "__main__":
    main()
