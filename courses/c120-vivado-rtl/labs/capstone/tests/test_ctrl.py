# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
from pathlib import Path

import rflab

LAB = Path(__file__).resolve().parents[1]


def test_registers():
    rflab.run(LAB, "v", ["../../build-info/hdl/axil_slave", "rf_ctrl"], "rf_ctrl", "tb_ctrl")
