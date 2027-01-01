# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
from pathlib import Path

import rflab

LAB = Path(__file__).resolve().parent.parent


def test_registers_and_meters():
    rflab.run(LAB, "v", ["axil_slave", "clock_meter", "build_info"], "build_info", "tb_build_info",
              {"GIT_HASH": 0x1234ABCD, "DIRTY": 1, "WINDOW": 1000})
