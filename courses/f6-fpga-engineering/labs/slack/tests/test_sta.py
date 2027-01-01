# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The course's timing analyzer against sums done by hand, on a netlist small enough to draw.

    a_reg --net--> LUT2 --net--> b_reg        both on clk, one register more on slow
    a_reg --net-----------------> c_reg       c_reg is on slow
"""
from __future__ import annotations

import json

import pytest

import sta
import xdc

M = sta.Model()
CLOCKS = "create_clock -name clk -period 4.0 [get_ports clk]\ncreate_clock -name slow -period 5.0 [get_ports slow]\n"


def ff(c: int, d: int, q: int) -> dict:
    return {"type": "FDRE", "parameters": {}, "attributes": {},
            "port_directions": {"C": "input", "CE": "input", "D": "input", "R": "input", "Q": "output"},
            "connections": {"C": [c], "CE": ["1"], "D": [d], "R": ["0"], "Q": [q]}}


@pytest.fixture
def netlist(tmp_path):
    clk, slow, pin, a, y, b, c = range(2, 9)
    cells = {"ffa": ff(clk, pin, a), "ffb": ff(clk, y, b), "ffc": ff(slow, a, c),
             "lut": {"type": "LUT2", "parameters": {}, "attributes": {}, "port_directions": {"I0": "input", "I1": "input", "O": "output"},
                     "connections": {"I0": [a], "I1": [b], "O": [y]}}}
    ports = {n: {"direction": d, "bits": [bit]} for n, d, bit in
             (("clk", "input", clk), ("slow", "input", slow), ("pin", "input", pin), ("b", "output", b), ("c", "output", c))}
    names = {n: {"hide_name": 0, "bits": [bit], "attributes": {}} for n, bit in
             (("clk", clk), ("slow", slow), ("pin", pin), ("a", a), ("y", y), ("b", b), ("c", c))}
    path = tmp_path / "tiny.json"
    path.write_text(json.dumps({"modules": {"tiny": {"attributes": {"top": "1"}, "ports": ports, "cells": cells, "netnames": names}}}))
    return path


def timer(netlist, extra: str = "") -> sta.Timer:
    return sta.Timer(sta.Netlist(netlist), xdc.parse(CLOCKS + extra)).analyze()


def path(t: sta.Timer, end: str) -> sta.Path_:
    return next(p for p in t.paths if p.end == end)


# a drives two loads, so its net has one load more than the cheapest; y drives one.
A_TO_B = M.clk2q + M.wire(2) + M.lut + M.wire(1)
A_TO_C = M.clk2q + M.wire(2)


def test_setup_slack_is_the_sum_in_module_8(netlist):
    """period + skew - uncertainty - setup - data. The skew is negative: the capture clock is early, and that costs time."""
    p = path(timer(netlist), "b_reg/D")
    assert M.skew < 0
    assert p.slack == pytest.approx(4.0 + M.skew - M.uncertainty - M.setup - A_TO_B)
    assert p.slack == pytest.approx(4.0 - 0.05 - 0.035 - 0.03 - 0.61)
    assert sum(p.levels.values()) == 1


def test_hold_has_no_period_in_it(netlist):
    fast = sta.Timer(sta.Netlist(netlist), xdc.parse("create_clock -name clk -period 1.0 [get_ports clk]")).analyze()
    slow = sta.Timer(sta.Netlist(netlist), xdc.parse("create_clock -name clk -period 100.0 [get_ports clk]")).analyze()
    b_to_b = (M.clk2q + M.wire(1) + M.lut + M.wire(1)) * M.min_scale         # the shortest way into b_reg
    assert fast.whs == pytest.approx(slow.whs) == pytest.approx(b_to_b - M.hold - abs(M.skew))


def test_two_clocks_use_the_closest_pair_of_edges(netlist):
    """4 ns to 5 ns: the launch at 4 and the capture at 5 are 1 ns apart (module 11)."""
    p = path(timer(netlist), "c_reg/D")
    assert (p.launch, p.capture, p.requirement) == ("clk", "slow", pytest.approx(1.0))
    assert p.slack == pytest.approx(1.0 + M.skew - M.uncertainty - M.setup - A_TO_C)


def test_max_delay_datapath_only_leaves_the_clocks_out(netlist):
    t = timer(netlist, "set_max_delay -datapath_only 2.0 -from [get_cells a_reg*] -to [get_cells c_reg*]")
    assert path(t, "c_reg/D").slack == pytest.approx(2.0 - M.setup - A_TO_C)
    assert not any(name == "c_reg/D" for _, name, *_ in t.hold)


def test_multicycle_adds_periods_of_the_capture_clock(netlist):
    t = timer(netlist, "set_multicycle_path 3 -setup -to [get_cells b_reg*]\nset_multicycle_path 2 -hold -to [get_cells b_reg*]")
    assert path(t, "b_reg/D").requirement == pytest.approx(12.0)
    assert path(t, "c_reg/D").requirement == pytest.approx(1.0)
    t = timer(netlist, "set_multicycle_path 3 -setup -to [get_cells c_reg*]")
    assert path(t, "c_reg/D").requirement == pytest.approx(1.0 + 2 * 5.0)        # periods of slow, not of clk


@pytest.mark.parametrize("line", [
    "set_clock_groups -asynchronous -group [get_clocks clk] -group [get_clocks slow]",
    "set_false_path -from [get_clocks clk] -to [get_clocks slow]",
])
def test_ignored_means_ignored_even_with_a_limit(netlist, line):
    """Clock groups and false paths outrank a maximum delay, in whatever order they are written."""
    limit = "set_max_delay -datapath_only 2.0 -from [get_cells a_reg*] -to [get_cells c_reg*]"
    for extra in (f"{line}\n{limit}", f"{limit}\n{line}"):
        t = timer(netlist, extra)
        assert t.ignored == 1 and not any(p.end == "c_reg/D" for p in t.paths)
        assert path(t, "b_reg/D").slack > 0                                  # the other path is still checked
