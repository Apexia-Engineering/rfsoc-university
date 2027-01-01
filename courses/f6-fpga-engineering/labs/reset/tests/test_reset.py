# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F6 module 15: how a reset lets go."""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

import f6lab

LAB = Path(__file__).resolve().parent.parent
SOURCES = ["../cdc-inject/rtl/skewed_bus", "reset_sync", "hot_ring"]


@pytest.mark.parametrize("case", ["random_release", "release_is_on_an_edge", "reset_at_power_on"])
def test_reset(case):
    f6lab.run(LAB, SOURCES, "hot_ring", "cocotb_reset", {"SKEW_PS": 1800}, tag=case, testcase=case)


@pytest.mark.skipif(os.environ.get("F6_SRC") != "solution" or os.environ.get("F6_HDL") != "sv",
                    reason="once is enough: the three styles do not depend on your answer")
def test_what_the_reset_is_connected_to():
    """Commenting the reset out moves it from the R pin to the CE pin. A separate process removes it."""
    sys.path.insert(0, str(LAB))
    import cells
    got = {s: cells.count(s) for s in cells.STYLES}
    assert (got["all_reset"]["on_reset"], got["all_reset"]["on_enable"]) == (51, 0)
    assert (got["commented"]["on_reset"], got["commented"]["on_enable"]) == (3, 48)
    assert (got["split"]["on_reset"], got["split"]["on_enable"]) == (3, 0)
