# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""140 module 4: the rewritten loops compute the same thing, and the histogram shows its hazard."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import hlslab
import numpy as np

LAB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB))
import hazard  # noqa: E402


def test_c_simulation() -> None:
    done = hlslab.build(__file__, ["sums.cpp", "tb_sums.cpp"])()
    assert done.returncode == 0, "\n" + done.stdout + done.stderr
    values = dict(re.findall(r"^(float, in order|float, four part sums)\s+(\S+)$", done.stdout, re.M))
    assert values["float, in order"] != values["float, four part sums"], "the two orders should differ in the last digits"


def test_the_hazard_is_real_and_an_ii_of_2_cures_it() -> None:
    for name, x in hazard.signals().items():
        want = np.bincount(x, minlength=256)
        assert (hazard.pipeline(x, ii=2) == want).all(), name
        lost = len(x) - hazard.pipeline(x).sum()
        # Every second sample of a run of equal samples is lost.
        runs = np.diff(np.flatnonzero(np.r_[True, x[1:] != x[:-1], True]))
        assert lost == (runs // 2).sum(), name


def test_registers_follow_the_arithmetic() -> None:
    table = json.loads((LAB / "partition_cost.json").read_text())
    for row in table["rows"]:
        # one register for each bit, and the output register
        assert row["registers"]["ff"] == (row["depth"] + 1) * table["width"]
        # a 6-input LUT is a 4-to-1 multiplexer, so the first level alone needs depth / 4 for each bit
        assert row["registers"]["lut"] >= row["depth"] // 4 * table["width"]
