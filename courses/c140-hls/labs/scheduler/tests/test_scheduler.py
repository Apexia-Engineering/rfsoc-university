# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""140 module 2: the scheduler obeys its own rules, agrees with UG1399, and with your bounds.py."""
from __future__ import annotations

import argparse
import importlib.util
import os
import sys
from collections import Counter
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB))
import sched  # noqa: E402

_which = LAB / os.environ.get("H140_SRC", "src") / "bounds.py"
_spec = importlib.util.spec_from_file_location("bounds", _which)
bounds = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bounds)


def dot(taps: int, banks: int) -> sched.Loop:
    return sched.dot(argparse.Namespace(taps=taps, banks=banks))


CASES = [
    *((make(None), ports, mhz) for make in (sched.energy, sched.window, sched.window_fixed, sched.feedback, sched.feedback_late, sched.floats, sched.histogram)
      for ports in (1, 2) for mhz in (100, 307.2)),
    *((dot(t, b), 2, 307.2) for t, b in ((4, 1), (16, 1), (16, 4), (16, 8), (15, 4))),
]


@pytest.mark.parametrize("loop,ports,mhz", CASES, ids=lambda v: getattr(v, "name", str(v)))
def test_every_schedule_is_legal(loop: sched.Loop, ports: int, mhz: float) -> None:
    """Run 40 overlapping iterations by hand: no value is used early, no port is used twice."""
    res = sched.schedule(loop, mhz, ports=ports)
    begin = {(n, o.name): (res.start[o.name][0] + n * res.ii, res.start[o.name][1]) for n in range(40) for o in loop.ops}
    use = Counter()
    for (n, name), (clock, ns) in begin.items():
        o = next(x for x in loop.ops if x.name == name)
        if o.memory:
            use[o.memory, clock] += 1
        if o.kind == "mul":
            use["mul", clock] += 1
        for source, ago in o.inputs:
            if n - ago < 0:
                continue
            s = next(x for x in loop.ops if x.name == source)
            c, t = begin[n - ago, source]
            wait, delay = sched.OPS[s.kind]
            done = (c + wait, delay) if wait else (c, t + delay)
            assert (clock, ns) >= done or clock > done[0], f"{name} in iteration {n} uses {source} before it is ready"
        if sched.OPS[o.kind][0] == 0:
            assert ns + sched.OPS[o.kind][1] <= res.usable_ns + 1e-9, f"{name} does not fit in its clock"
    assert max((v for (what, _), v in use.items() if what != "mul"), default=0) <= ports
    assert max((v for (what, _), v in use.items() if what == "mul"), default=0) == res.multipliers


def test_ii_and_depth_match_the_three_logs_in_ug1399() -> None:
    """UG1399 prints 'Final II: 2, Depth: 3', 'Final II: 4, Depth: 4' and 'Final II: 2, Depth: 3' for these loops."""
    r = sched.schedule(sched.window(), 100)
    assert (r.ii, r.depth) == (2, 3)
    r = sched.schedule(sched.feedback())
    assert (r.ii, r.depth) == (4, 4)
    r = sched.schedule(sched.feedback_late())
    assert (r.ii, r.depth) == (2, 3)


def test_histogram_needs_two_clocks() -> None:
    """UG1399, Managing Pipeline Dependencies: read and write take turns, 'resulting in a loop II of 2'."""
    assert sched.schedule(sched.histogram()).ii == 2


def test_a_loop_without_an_output_disappears() -> None:
    assert sched.schedule(sched.forgotten()).latency == 0


def test_sharing_follows_the_ii() -> None:
    assert [sched.schedule(dot(16, b)).multipliers for b in (1, 2, 4, 8)] == [2, 4, 8, 16]


# ---------------------------------------------------------------- your bounds.py
@pytest.mark.parametrize("taps,banks,ports", [(16, 1, 2), (16, 1, 1), (16, 4, 2), (15, 4, 2), (3, 1, 2), (16, 16, 2)])
def test_ii_from_ports(taps: int, banks: int, ports: int) -> None:
    res = sched.schedule(dot(taps, banks), ports=ports)
    busiest = -(-taps // banks)                      # the first memory gets the extra element
    assert bounds.ii_from_ports(busiest, ports) == res.ii


def test_ii_from_loop() -> None:
    # load 1 clock, multiply 2, store 1, and back to the load of the next iteration
    assert bounds.ii_from_loop(1 + 2 + 1, 1) == sched.schedule(sched.feedback()).ii
    # the same operations, but the load feeds the next iteration too: two iterations each time round
    assert bounds.ii_from_loop(1 + 2 + 1, 2) == sched.schedule(sched.feedback_late()).ii
    assert bounds.ii_from_loop(4, 1) == sched.schedule(sched.floats()).ii


@pytest.mark.parametrize("make", [sched.energy, sched.window, sched.feedback, sched.floats])
def test_loop_clocks(make) -> None:
    res = sched.schedule(make())
    assert bounds.loop_clocks(make().trip, res.ii, res.depth) == res.latency


def test_gxx_removes_the_same_loop() -> None:
    import lost

    code = lost.instructions()
    assert any("mul" in line or "madd" in line for line in code["kept"])
    assert not any("mul" in line or "madd" in line for line in code["lost"])
