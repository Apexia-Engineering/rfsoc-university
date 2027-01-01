# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""140 module 2: three sums to do before you start a synthesis run (reference answer)."""
import math


def ii_from_ports(accesses: int, ports: int) -> int:
    """Each clock offers `ports` accesses, and the same clocks come round every II."""
    return max(1, math.ceil(accesses / ports))


def ii_from_loop(clocks: int, distance: int = 1) -> int:
    """`distance` iterations start in the time the result takes to come round."""
    return max(1, math.ceil(clocks / distance))


def loop_clocks(trip: int, ii: int, depth: int) -> int:
    """The last iteration starts trip - 1 intervals after the first, and then needs its full depth."""
    return (trip - 1) * ii + depth
