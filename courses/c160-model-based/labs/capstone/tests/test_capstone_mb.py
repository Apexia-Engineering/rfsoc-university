# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Run the capstone's own cocotb tests on the core with the model-based chain inside.

With the stand-in chain the comparison is bit for bit. A chain from HDL Coder rounds in other
places, so for that one (LAB_CHAIN) only the test that allows for it runs: see tb_mb.py.
"""
import os
import sys
from pathlib import Path

import numpy as np
import pytest
from cocotb_tools.runner import get_runner

LAB = Path(__file__).resolve().parent.parent
CAP = LAB.parents[3] / "capstone"
SRC = os.environ.get("LAB_SRC", "exercise")
CHAIN = os.environ.get("LAB_CHAIN", "")
N = int(os.environ.get("LAB_N") or 64)
REUSED = ["spectrum_ctrl.sv", "averager.sv", "axil_regs.sv", "sdp_ram.sv"]
SAME_TESTS = ("small_registers|any_one_frame|any_back_to_back_frames|any_tones_above_and_below_the_nco|"
              "small_runs_back_to_back|small_soft_reset_mid_run|small_overflow|any_gap_is_flagged_and_sticks")

paths = [str(LAB / "tests"), str(CAP / "tests"), str(CAP / "model"), str(LAB)]
sys.path[:0] = paths
os.environ["PYTHONPATH"] = os.pathsep.join([*paths, os.environ.get("PYTHONPATH", "")]).rstrip(os.pathsep)


def simulate(module: str, only: str) -> None:
    runner = get_runner("icarus")
    build = LAB / "build" / f"{SRC}_{N}"
    chain = [LAB / "rtl/spectrum_chain_model.sv"]
    if CHAIN:                                         # a folder from HDL Coder: everything but its testbench
        chain = sorted(f for f in Path(CHAIN).resolve().glob("*.v") if "_tb" not in f.stem)
    runner.build(sources=[*(CAP / "rtl" / f for f in REUSED), *chain, LAB / SRC / "chain_adapter.sv",
                          LAB / "rtl/spectrum_core_mb.v"],
                 hdl_toplevel="spectrum_core_mb", parameters={"N": N}, build_dir=build, always=True,
                 defines={} if CHAIN else {"CHAIN_HAS_N": 1}, timescale=("1ns", "1ps"))
    runner.test(hdl_toplevel="spectrum_core_mb", test_module=module, test_dir=LAB / "tests", build_dir=build,
                test_filter=only, extra_env={"CAP_N": str(N)}, results_xml=str(build / f"{module}.xml"))


def test_the_judge_can_say_no():
    """compare.py passes the golden answer and fails a wrong bin, a lost bit, and a floor of zeros."""
    import compare
    sm = compare.sm
    golden = sm.measure(*sm.simulate([(1300.0, 0.25)], sm.NFFT, seed=3), 0)
    assert compare.report(compare.judge(golden, golden)) == 0
    quiet = golden < np.median(golden)
    for wrong in (np.roll(golden, 1), golden // 4, np.where(quiet, 0, golden).astype(np.uint64)):
        assert compare.report(compare.judge(golden, wrong)) == 1


def test_several_runs_within_tolerance():
    simulate("tb_mb", "")


@pytest.mark.skipif(bool(CHAIN), reason="a generated chain is close to the model, not equal to it")
def test_the_capstones_own_tests():
    simulate("tb_core", SAME_TESTS)
