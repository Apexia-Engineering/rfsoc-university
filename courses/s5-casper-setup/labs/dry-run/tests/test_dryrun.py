# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The parts that need no CASPER clone always run. With MLIB_DEVEL_PATH set, so does the real flow."""
import os
import sys
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import dryrun  # noqa: E402


def test_the_periph_file_is_what_the_flow_parses():
    d = yaml.safe_load(dryrun.periph_file())
    blocks = {b["name"]: b for b in d["yellow_blocks"].values()}
    assert set(blocks) == {"RFSoC4x2", *(n for n, _ in dryrun.REGISTERS)}
    assert blocks["RFSoC4x2"]["tag"] == "xps:xsg" and blocks["RFSoC4x2"]["clk_rate"] == 245.76
    ports = d["user_modules"][dryrun.NAME]["ports"]
    assert f"{dryrun.NAME}_ain_user_data_out" in ports and f"{dryrun.NAME}_sum_a_b_user_data_in" in ports


def test_read_map():
    text = "ain           3 a0000000         4     \nsys           1 a0000020         20    \n"
    assert dryrun.read_map(text) == {"ain": 0xA0000000, "sys": 0xA0000020}


def test_fabric_mhz():
    top = "    .DIVCLK(1),\n    .DIVIDE(4.0),\n    .MULTIPLY(8.0),\n    .PERIOD(8.138)\n"
    assert dryrun.fabric_mhz(top) == pytest.approx((983.04, 245.76))
    assert dryrun.fabric_mhz(top, 61.44)[0] < 800, "half the input leaves the MMCM's range"


@pytest.mark.skipif("MLIB_DEVEL_PATH" not in os.environ, reason="set MLIB_DEVEL_PATH to an mlib_devel clone")
def test_the_real_middleware(tmp_path):
    code, log, _ = dryrun.dry_run(Path(os.environ["MLIB_DEVEL_PATH"]), tmp_path / "build" / dryrun.NAME)
    assert code == 0, log[-2000:]
    got = dryrun.read_map((tmp_path / "build" / dryrun.NAME / "core_info.tab").read_text())
    assert {n: got[n] for n in dryrun.MAP} == dryrun.MAP
