# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Name an I/Q fault from two known tones. F4 module 7.

diagnose(x, tones) gets a complex capture and the frequencies (Hz) you sent, and returns
one of: "healthy", "mirrored", "imbalance", "timing", "real-only".
"""
from __future__ import annotations

import numpy as np

from iq import level_at


def diagnose(x: np.ndarray, tones: list[float]) -> str:
    # rejection[i]: how far tone i stands above its mirror image, in dB
    rejection = [level_at(x, f) - level_at(x, -f) for f in tones]
    if all(r < -10 for r in rejection):
        return "mirrored"
    if all(abs(r) < 1 for r in rejection):
        return "real-only"
    if all(r > 50 for r in rejection):
        return "healthy"
    # A gain or phase error costs every tone the same. A time error grows with frequency.
    if max(rejection) - min(rejection) > 2:
        return "timing"
    return "imbalance"
