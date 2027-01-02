# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
from pathlib import Path

import pytest

import rflab

LAB = Path(__file__).resolve().parent.parent


@pytest.mark.parametrize("hdl", rflab.languages())
def test_player(hdl):
    rflab.run(LAB, hdl, ["waveform_ram", "dac_player", "player_path"], "player_path", "tb_player", {"ADDR_WIDTH": 6})
