# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F6 module 6: the wrapper must follow the core when somebody configures it differently."""
from pathlib import Path

import pytest

import f6lab

LAB = Path(__file__).resolve().parent.parent


@pytest.mark.parametrize("latency", [3, 4, 6])
def test_core_configured_with(latency):
    f6lab.run(LAB, ["mult_core", "scaler"], "scaler", "cocotb_scaler", parameters={"LATENCY": latency}, tag=f"latency{latency}")
