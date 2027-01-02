# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import c210lab  # noqa: E402


@pytest.mark.parametrize("hdl", c210lab.hdls())
def test_freeze_ctrl(hdl):
    """Short counters, so the simulation is quick. The rules are the same at full length."""
    p = {"N_CH": 4, "HOLD": 60, "DWELL": 25}
    c210lab.run(__file__, hdl, ["freeze_ctrl"], "freeze_ctrl", "tb_freeze_ctrl", parameters=p,
                extra_env={k: str(v) for k, v in p.items()})
