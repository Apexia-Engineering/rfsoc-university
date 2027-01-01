# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Run the cocotb checks on both languages."""
import sys
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(LAB), str(LAB.parent)]
import e2lab  # noqa: E402

ENV = {"PYTHONPATH": f"{LAB}:{LAB / 'tests'}"}


@pytest.mark.parametrize("hdl", e2lab.hdls())
def test_requant(hdl):
    e2lab.run(__file__, hdl, ["requant"], "requant", "tb_requant", extra_env=ENV)


@pytest.mark.parametrize("hdl", e2lab.hdls())
def test_xeng(hdl):
    e2lab.run(__file__, hdl, ["xeng"], "xeng", "tb_xeng", parameters={"NCH": 8}, extra_env={**ENV, "NCH": "8"})


@pytest.mark.parametrize("hdl", e2lab.hdls())
def test_core(hdl):
    e2lab.run(__file__, hdl, ["requant", "xeng", "corr_core"], "corr_core", "tb_core",
              parameters={"NCH": 8}, extra_env={**ENV, "NCH": "8"})
