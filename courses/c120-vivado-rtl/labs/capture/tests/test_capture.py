# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
from pathlib import Path

import pytest

import rflab

LAB = Path(__file__).resolve().parent.parent


@pytest.mark.parametrize("hdl", rflab.languages())
def test_capture_path(hdl):
    rflab.run(LAB, hdl, ["axis_capture", "axis_fifo", "capture_path"], "capture_path", "tb_capture",
              {"WIDTH": 32, "ADDR_WIDTH": 5})
