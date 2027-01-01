# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The behaviour must stay, and the path between registers must be short."""
from pathlib import Path

import pytest

import rflab

LAB = Path(__file__).resolve().parent.parent
MOST_LUTS = 4                               # 491.52 MHz leaves room for 3 to 7, and carry chains need some of it


@pytest.mark.parametrize("hdl", rflab.languages())
def test_behaviour(hdl):
    rflab.run(LAB, hdl, ["level_trigger"], "level_trigger", "tb_trigger", {"LANES": 8})


@pytest.mark.parametrize("hdl", rflab.languages())
def test_path_is_short(hdl):
    d = rflab.depth(rflab.netlist(LAB, hdl, ["level_trigger"], "level_trigger", {"LANES": 8}))
    print(d)
    assert d["luts_in_path"] <= MOST_LUTS, (
        f"{d['luts_in_path']} LUTs and {d['carry8_in_path']} carry blocks between two registers: {MOST_LUTS} LUTs is the limit")
