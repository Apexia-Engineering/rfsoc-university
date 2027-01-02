# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Three questions to ask every capture before you look for a bug in it. You write the answers."""
from __future__ import annotations

from capture import Capture


def constant_bits(cap: Capture) -> dict[str, list[int]]:
    """For each probe, which bits never change in the whole capture. Probes with none are left out.

    A bit that never moves is either idle, or not connected, or sampled by the wrong clock.
    """
    raise NotImplementedError("constant_bits: your code")


def steps(cap: Capture, counter: str) -> set[int]:
    """By how much a counter moves from one sample to the next, as a set, standing still left out.

    A counter that counts by 1 in the HDL must move by 1 here. If it does not, the ILA's clock is
    not the counter's clock. Mind the wrap from the highest value back to 0.
    """
    raise NotImplementedError("steps: your code")


def latency(cap: Capture, address: str, data: str) -> int | None:
    """After how many samples does `data` show the word that `address` asked for?

    The memory holds its own index: word k contains k. Try 0, 1, 2 ... 8 and return the one that is
    right for every sample after the trigger where it can be checked. None if no number fits.
    """
    raise NotImplementedError("latency: your code")
