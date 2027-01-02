# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""140 module 2: three sums to do before you start a synthesis run. Finish the functions.

Then run `make test`. The tests compare your answers with what sched.py finds by trying.
"""
import math


def ii_from_ports(accesses: int, ports: int) -> int:
    """Smallest II when one iteration makes `accesses` reads or writes on a memory with `ports` ports."""
    return 1  # your line


def ii_from_loop(clocks: int, distance: int = 1) -> int:
    """Smallest II when a result needs `clocks` clocks to come back to where it is used,
    `distance` iterations later."""
    return 1  # your line


def loop_clocks(trip: int, ii: int, depth: int) -> int:
    """Clocks from the start of the first iteration to the end of the last one."""
    return trip * depth  # that is a loop that is not pipelined. Change it.
