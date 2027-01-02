# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Remove a symmetric fixture from a two-port measurement. Complete the four functions. Needs NumPy.

    python3 work/deembed.py data/board.s2p data/thru.s2p
    python3 work/deembed.py data/board.s2p data/thru-old.s2p
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import touchstone  # noqa: E402


def s_to_t(s):
    """Transfer matrices, shape (points, 2, 2). S does not multiply along a chain. T does.

    T = 1/S21 * [[-det(S), S11], [-S22, 1]]   with det(S) = S11 S22 - S12 S21
    """
    return None  # your code: np.stack builds the matrices, or fill an array of zeros entry by entry


def t_to_s(t):
    """The way back."""
    return None  # your code: solve the definition of T for S. S21 = 1/T22 is a good start


def deembed(measured, left, right):
    """S of the device alone: measured = left * device * right, in T matrices."""
    return None  # your code: matrices do not commute, so each inverse goes on its own side


def split_thru(f, thru):
    """Half of a symmetric thru, as if its two halves were matched lines: half the loss, half the phase.

    The phase has to be unwrapped first. At the lowest frequency it must be less than half a turn.
    """
    return None  # your code: np.unwrap(np.angle(...)), and no reflections


# ---- given
def main(board, thru):
    m, t = touchstone.read(board), touchstone.read(thru)
    half = split_thru(t.f, t.s)
    d = deembed(m.s, half, half)
    db = lambda x: 20 * np.log10(np.abs(x))
    print("insertion loss in dB      board     fixture      device")
    for mhz in (3300, 3500, 3750, 4000, 4200):
        i = int(np.argmin(abs(m.f - mhz * 1e6)))
        print(f"  {mhz} MHz         {-db(m.s[i, 1, 0]):8.2f}    {-db(t.s[i, 1, 0]):8.2f}    {-db(d[i, 1, 0]):8.2f}")
    top = max(float(np.linalg.svd(x, compute_uv=False)[0] ** 2) for x in d)
    print(f"  most power out for 1 W in: {top:.3f} W" + ("   the device makes power: too much was removed" if top > 1.02 else ""))


if __name__ == "__main__":
    main(*sys.argv[1:3])
