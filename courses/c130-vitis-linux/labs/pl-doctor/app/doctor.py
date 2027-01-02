# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Find the first broken layer between a block in the PL and the program that uses it.

Your file. The order of the checks is the whole point: each layer needs the one before it, so
the first failure is the one to repair, and everything after it is only an echo. Board in
board.py reads the files for you. Return one of these names, in this order, and a sentence:

    pl          no bitstream is loaded
    node        the device tree has no node at the address
    status      the node is switched off
    device      the node made no platform device
    deferred    a driver wants the device and is waiting for something
    driver      no driver has the device
    window      UIO maps less than the block has
    interrupt   no line in /proc/interrupts, or the wrong number
    silent      right number, and no interrupt between the two looks
    storm       more than 100,000 interrupts a second
    ok
"""
from __future__ import annotations

from board import Board, Want


def diagnose(b: Board, want: Want, later: Board | None = None, seconds: float = 1.0) -> tuple[str, str]:
    """(layer, what to do about it). `later` is the same board `seconds` later, while it works."""
    device = b.device(want.address)
    if device is None or b.driver(device) is None:
        return "driver", "the driver does not work"     # true, and no help: which of six reasons?
    return "ok", "it has a driver"
