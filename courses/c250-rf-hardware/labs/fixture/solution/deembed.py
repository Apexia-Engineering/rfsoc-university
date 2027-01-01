# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Remove a symmetric fixture from a two-port measurement. Needs NumPy.

    python3 solution/deembed.py data/board.s2p data/thru.s2p
    python3 solution/deembed.py data/board.s2p data/thru-old.s2p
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
    s11, s12, s21, s22 = s[:, 0, 0], s[:, 0, 1], s[:, 1, 0], s[:, 1, 1]
    det = s11 * s22 - s12 * s21
    return np.stack([np.stack([-det, s11], -1), np.stack([-s22, np.ones_like(s11)], -1)], -2) / s21[:, None, None]


def t_to_s(t):
    """The way back."""
    t11, t12, t21, t22 = t[:, 0, 0], t[:, 0, 1], t[:, 1, 0], t[:, 1, 1]
    det = t11 * t22 - t12 * t21
    return np.stack([np.stack([t12, det], -1), np.stack([np.ones_like(t11), -t21], -1)], -2) / t22[:, None, None]


def deembed(measured, left, right):
    """S of the device alone: measured = left * device * right, in T matrices."""
    return t_to_s(np.linalg.inv(s_to_t(left)) @ s_to_t(measured) @ np.linalg.inv(s_to_t(right)))


def split_thru(f, thru):
    """Half of a symmetric thru, as if its two halves were matched lines: half the loss, half the phase.

    The phase has to be unwrapped first. At the lowest frequency it must be less than half a turn.
    """
    s21 = thru[:, 1, 0]
    phase = np.unwrap(np.angle(s21))
    half = np.sqrt(np.abs(s21)) * np.exp(1j * phase / 2)
    zero = np.zeros_like(half)
    return np.stack([np.stack([zero, half], -1), np.stack([half, zero], -1)], -2)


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
