# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F8 module 5: your testbench must pass the good filter and fail every broken one."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

import f8lab

LAB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB))
from mutants import EQUIVALENT, MUTANTS, write  # noqa: E402


def run(hdl: str, name: str) -> bool:
    """Run the testbench on one version of the filter. True if it passed."""
    ext = "sv" if hdl == "sv" else "vhd"
    dut = f"../verify/rtl/fir_pipe.{ext}" if name == "good" else f"../verify/build/mutants/{name}/fir_pipe.{ext}"
    if name != "good":
        write(name, hdl)
    sources = [f"../golden-model/export/fir_coefs_pkg.{ext}", dut]
    return f8lab.passed(f8lab.run(LAB, hdl, "fir_pipe", sources, "fir_bench", tag=name, check=False))


@pytest.mark.parametrize("hdl", f8lab.hdls())
def test_passes_the_good_filter(hdl):
    assert run(hdl, "good"), "the testbench fails the correct filter"


@pytest.mark.parametrize("hdl", f8lab.hdls())
@pytest.mark.parametrize("name", MUTANTS)
def test_catches(name, hdl):
    assert not run(hdl, name), f"the testbench passes a filter that {MUTANTS[name][0]}"


@pytest.mark.parametrize("hdl", f8lab.hdls())
@pytest.mark.parametrize("name", EQUIVALENT)
def test_passes_a_harmless_change(name, hdl):
    assert run(hdl, name), f"the testbench fails a filter that only differs on paper: {EQUIVALENT[name][0]}"
