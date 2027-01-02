# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The module 9 capture path as a Python package: one RF-ADC channel, 307.2 MSPS complex, by DMA.

    from rfsocu_capture import open_overlay       on the board, as root
    ol, cap = open_overlay()
    x = cap.capture(1 << 20)

`Capture` and `samples` need only NumPy, so they work, and are tested, without a board.
"""
from .driver import Capture, CaptureError, open_overlay

__all__ = ["Capture", "CaptureError", "open_overlay"]
__version__ = "0.1.0"
