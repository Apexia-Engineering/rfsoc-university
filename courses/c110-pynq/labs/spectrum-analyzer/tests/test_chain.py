# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Simulate iq_join feeding the capstone core, wired right and wired crossed."""
import os
import sys
from pathlib import Path

import pytest
from cocotb_tools.runner import get_runner

LAB = Path(__file__).resolve().parents[1]
CAP = LAB.parents[3] / "capstone"
PATHS = [str(LAB / "tests"), str(CAP / "tests"), str(CAP / "model")]


@pytest.mark.parametrize("swap", [0, 1], ids=["as-wired", "iq-crossed"])
def test_chain(swap, monkeypatch):
    monkeypatch.setenv("PYTHONPATH", os.pathsep.join([*PATHS, os.environ.get("PYTHONPATH", "")]).rstrip(os.pathsep))
    monkeypatch.setattr(sys, "path", [*PATHS, *sys.path])
    runner, build = get_runner("icarus"), LAB / "build" / f"chain-{swap}"
    sources = [LAB.parent / "capture-overlay" / "rtl" / "iq_join.v", *sorted((CAP / "rtl").glob("*.sv")),
               CAP / "rtl" / "spectrum_core.v", LAB / "tests" / "chain.v"]
    runner.build(sources=sources, hdl_toplevel="chain", parameters={"N": 64, "SWAP": swap}, build_dir=build,
                 timescale=("1ns", "1ps"), always=True)
    runner.test(hdl_toplevel="chain", test_module="tb_chain", build_dir=build, test_dir=LAB / "tests",
                extra_env={"CHAIN_N": "64", "CHAIN_SWAP": str(swap)}, results_xml=str(build / "results.xml"))
