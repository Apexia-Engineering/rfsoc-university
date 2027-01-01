#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Does a kernel keep up with a converter that cannot wait?

    python3 rates.py                                     four kernels behind the same converter
    python3 rates.py --msps 307.2 --ii 1 --block 4096 --overhead 12 --fifo 1024

msps       complex samples per microsecond from the converter
clock      the kernel's clock, MHz (default 307.2)
lanes      samples the kernel takes in one turn of its loop
ii         clocks per turn
block      samples per call, 0 for a loop that never ends
overhead   clocks between the last turn of one call and the first of the next
fifo       samples a FIFO in front of the kernel can hold
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass


@dataclass
class Kernel:
    msps: float
    clock: float = 307.2
    lanes: int = 1
    ii: int = 1
    block: int = 0
    overhead: int = 0
    fifo: int = 0

    @property
    def takes(self) -> float:
        """Samples per microsecond the kernel can take, call after call."""
        if not self.block:
            return self.clock * self.lanes / self.ii
        turns = self.block / self.lanes
        return self.clock * self.block / (turns * self.ii + self.overhead)

    @property
    def lost(self) -> float:
        """The share of the samples that is lost in the long run."""
        return max(0.0, 1 - self.takes / self.msps)

    @property
    def first_loss_us(self) -> float:
        """How long the FIFO hides it. Infinite if the kernel keeps up."""
        excess = self.msps - self.takes
        return self.fifo / excess if excess > 1e-9 else float("inf")

    def verdict(self) -> str:
        if self.lost == 0:
            return "keeps up"
        when = f", first loss after {self.first_loss_us / 1000:.2f} ms" if self.fifo else ""
        return f"loses {100 * self.lost:.2f} % of the samples{when}"


EXAMPLES = [
    ("one lane, II 1, decimate by 16", Kernel(307.2)),
    ("one lane, II 1, decimate by 2", Kernel(2457.6)),
    ("eight lanes, II 1, decimate by 2", Kernel(2457.6, lanes=8)),
    ("eight lanes, II 2, decimate by 2", Kernel(2457.6, lanes=8, ii=2)),
    ("one lane, II 1, 4096 per call, 12 clocks between calls, FIFO 1024", Kernel(307.2, block=4096, overhead=12, fifo=1024)),
]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--msps", type=float)
    for name, default in (("clock", 307.2), ("lanes", 1), ("ii", 1), ("block", 0), ("overhead", 0), ("fifo", 0)):
        ap.add_argument(f"--{name}", type=type(default), default=default)
    args = ap.parse_args()
    if args.msps is None:
        for name, k in EXAMPLES:
            print(f"{name}\n    converter {k.msps:.1f} MSPS, kernel {k.takes:.1f} MSPS: {k.verdict()}")
        return 0
    k = Kernel(**vars(args))
    print(f"converter {k.msps:.1f} MSPS, kernel {k.takes:.2f} MSPS: {k.verdict()}")
    return 0 if k.lost == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
