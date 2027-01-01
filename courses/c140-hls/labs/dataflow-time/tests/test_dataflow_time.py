# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""140 module 13: the formulas against a clock-by-clock simulation, and against common sense."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dataflow_time as dt  # noqa: E402
from dataflow_time import Loop  # noqa: E402


def clock_by_clock(loops: list[Loop], calls: int, depth: int) -> int:
    """The FIFO case again, one clock at a time. A loop takes a value when one is waiting and when the
    values it has sent or is still working on fit into its own pipeline and the next FIFO."""
    total, n = loops[0].trips * calls, loops[0].trips
    taken = [0] * len(loops)
    free_at = [0] * len(loops)
    arrives: list[list[int]] = [[0] * total] + [[] for _ in loops]
    clock = 0
    while len(arrives[-1]) < total:
        before = list(taken)                                # what every loop sees at the start of the clock
        for s, x in enumerate(loops):
            k = before[s]
            if k == total or clock < free_at[s] or k >= len(arrives[s]) or arrives[s][k] > clock:
                continue
            if s + 1 < len(loops) and k - before[s + 1] >= depth + (x.depth + x.ii - 1) // x.ii:
                continue
            taken[s] += 1
            free_at[s] = clock + x.ii + (dt.GAP if taken[s] % n == 0 else 0)
            arrives[s + 1].append(clock + x.depth + 1)
        clock += 1
    return arrives[-1][-1] - 1


@pytest.mark.parametrize("iis", [(1, 1, 1), (1, 1, 4), (4, 1, 1), (2, 3, 1)])
@pytest.mark.parametrize("calls, depth", [(1, 2), (3, 2), (3, 16)])
def test_fifo_formula(iis, calls, depth) -> None:
    loops = [Loop(40, ii, 7) for ii in iis]
    assert dt.fifo(loops, calls, depth) == clock_by_clock(loops, calls, depth)


def test_one_call_through_pipos_gains_nothing() -> None:
    loops = [Loop(1024)] * 3
    assert dt.pipo(loops, 1) == dt.sequential(loops, 1) == 3101
    assert dt.fused(loops, 1) == 1053
    assert dt.fifo(loops, 1) == 1055


def test_many_calls_cost_the_slowest_loop() -> None:
    loops = [Loop(1024, 1), Loop(1024, 4), Loop(1024, 1)]
    for way in (dt.pipo, dt.fifo):
        interval = (way(loops, 50) - way(loops, 10)) / 40
        assert interval == pytest.approx(loops[1].cycles, rel=0.005)
