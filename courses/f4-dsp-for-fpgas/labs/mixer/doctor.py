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
    # TODO: decide from `rejection` alone. Ask, in this order:
    #   is the mirror image the strong one? are both sides equal? is there no image to speak of?
    #   is the rejection the same for both tones, or worse at the higher frequency?
    return "healthy"
