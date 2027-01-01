# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Build the core with Icarus at a few FFT lengths and run the cocotb tests in tb_core.py."""
from __future__ import annotations

import os
from pathlib import Path

import pytest
from cocotb_tools.runner import get_runner

CAP = Path(__file__).resolve().parent.parent
# RTL=/some/other/folder tests another copy, which is how `make mutate` checks these tests.
RTL = Path(os.environ.get("RTL", CAP / "rtl")).resolve()
BUILD = Path(os.environ.get("BUILD", CAP / "build")).resolve()


def simulate(top: str, module: str, n: int, tests: str) -> None:
    runner = get_runner("icarus")
    build_dir = BUILD / f"{top}_{n}"
    runner.build(sources=[*sorted(RTL.glob("*.sv")), *sorted(RTL.glob("*.v"))], hdl_toplevel=top,
                 parameters={"N": n}, build_dir=build_dir, timescale=("1ns", "1ps"), always=True)
    runner.test(hdl_toplevel=top, test_module=module, test_dir=CAP / "tests", build_dir=build_dir,
                test_filter=tests, extra_env={"CAP_N": str(n)},
                results_xml=str(build_dir / f"{module}.xml"))


@pytest.mark.parametrize("n,tests", [
    (64, "any_|small_"),                       # everything
    (256, "any_"),                             # an even number of stages, and a block RAM stage
    (4096, "full_"),                           # the real size, one frame of noise and a tone
])
def test_core(n, tests):
    simulate("spectrum_core", "tb_core", n, tests)


def test_averager_at_2_to_the_16():
    """65536 frames of the largest possible power: too long for the whole core, quick for this part."""
    simulate("averager", "tb_averager", 8, "")
