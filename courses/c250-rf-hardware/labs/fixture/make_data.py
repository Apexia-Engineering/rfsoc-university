#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Make the synthetic fixture files in data/: python3 make_data.py

A test board has an SMA launch and 30 mm of trace on each side of a small filter. thru.s2p is a second board
with the two halves joined and no filter. thru-old.s2p is the same coupon from another batch, whose material
loses 40 % more. Everything comes from circuit equations plus a little seeded noise. None of it was measured.
"""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import networks as nw  # noqa: E402
import touchstone as ts  # noqa: E402

NOTE = ("SPDX-FileCopyrightText: 2026 Apexia LLC", "SPDX-License-Identifier: MIT",
        "Synthetic data from courses/c250-rf-hardware/labs/fixture/make_data.py")
F = np.arange(500e6, 6000.1e6, 25e6)


def half(f, loss=1.0):
    """SMA launch (a little too capacitive) and 30 mm of trace, seen from the connector."""
    w = 2 * np.pi * f
    return nw.chain(nw.shunt(1j * w * 60e-15), nw.series(1j * w * 80e-12), nw.line(f, 50, 0.030, 3.0, 9.0 * loss, 0.7))


def mirror(m):
    """The same network seen from its other end."""
    out = m.copy()
    out[:, 0, 0], out[:, 1, 1] = m[:, 1, 1], m[:, 0, 0]
    return out


def device(f):
    return nw.bandpass(f, 3.3e9, 4.2e9, order=3, q=250)


def main():
    rng = np.random.default_rng(6)
    (HERE / "data").mkdir(exist_ok=True)
    jobs = {"board": (nw.chain(half(F), device(F), mirror(half(F))), "The filter on its test board, SMA to SMA"),
            "thru": (nw.chain(half(F), mirror(half(F))), "The two halves of the test board joined, no filter"),
            "thru-old": (nw.chain(half(F, 1.4), mirror(half(F, 1.4))), "The same coupon from another batch of material")}
    for name, (m, what) in jobs.items():
        s = nw.to_s(m)
        s += 1e-4 * (rng.standard_normal(s.shape) + 1j * rng.standard_normal(s.shape))
        ts.write(HERE / "data" / f"{name}.s2p", ts.Network(F, s), "RI", NOTE + (what,))


if __name__ == "__main__":
    main()
