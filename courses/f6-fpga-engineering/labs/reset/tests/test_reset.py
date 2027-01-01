# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F6 module 15: how a reset lets go."""
from __future__ import annotations

from pathlib import Path

import pytest

import f6lab

LAB = Path(__file__).resolve().parent.parent
SOURCES = ["../cdc-inject/rtl/skewed_bus", "reset_sync", "hot_ring"]


@pytest.mark.parametrize("case", ["random_release", "release_is_on_an_edge", "reset_at_power_on"])
def test_reset(case):
    f6lab.run(LAB, SOURCES, "hot_ring", "cocotb_reset", {"SKEW_PS": 1800}, tag=case, testcase=case)
