#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""A bad network between two programs on one computer: a UDP relay that loses, swaps and repeats.

    python3 src/relay.py 5004 127.0.0.1 5005 --burst 0.002 40 --swap 0.01 --twice 0.005

--burst P N: at each packet, start with probability P to drop N in a row. --single P drops one.
"""
from __future__ import annotations

import argparse
import random
import socket
import sys


class Mishaps:
    """Decides what happens to each packet. Seeded, so a run can be repeated."""

    def __init__(self, burst=(0.0, 0), single=0.0, swap=0.0, twice=0.0, seed=1):
        self.rng, self.burst, self.single, self.swap, self.twice = random.Random(seed), burst, single, swap, twice
        self.dropping, self.held, self.dropped = 0, None, 0

    def through(self, packet: bytes) -> list[bytes]:
        r = self.rng.random
        if self.dropping == 0 and r() < self.burst[0]:
            self.dropping = self.burst[1]
        if self.dropping or r() < self.single:
            self.dropping = max(self.dropping - 1, 0)
            self.dropped += 1
            return []
        out = [packet] * (2 if r() < self.twice else 1)
        if self.held is not None:
            out, self.held = out + [self.held], None
        elif r() < self.swap:
            self.held = out.pop()                   # goes out behind the next one
        return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("listen", type=int)
    ap.add_argument("host")
    ap.add_argument("port", type=int)
    ap.add_argument("--burst", nargs=2, default=(0, 0), metavar=("P", "N"))
    ap.add_argument("--single", type=float, default=0.0)
    ap.add_argument("--swap", type=float, default=0.0)
    ap.add_argument("--twice", type=float, default=0.0)
    ap.add_argument("--seed", type=int, default=1)
    a = ap.parse_args()
    m = Mishaps((float(a.burst[0]), int(a.burst[1])), a.single, a.swap, a.twice, a.seed)
    inside, outside = socket.socket(socket.AF_INET, socket.SOCK_DGRAM), socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    inside.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4 << 20)
    inside.bind(("127.0.0.1", a.listen))
    print(f"relay on port {inside.getsockname()[1]}", flush=True)
    while True:
        for p in m.through(inside.recv(65536)):
            outside.sendto(p, (a.host, a.port))


if __name__ == "__main__":
    sys.exit(main())
