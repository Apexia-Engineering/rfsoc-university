# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F8 module 8: one filter by three routes, all held to the same eight samples.

The hand-written and the generated Verilog run the testbench of module 4, gaps and
stalls included. The HLS C++ runs its own test bench, compiled with g++, which is
what Vitis HLS calls C simulation.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

import f8lab

LAB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(f8lab.LABS / "two-bugs" / "tests"))  # cocotb finds test_smooth3 there


def test_hls_c_simulation():
    compiler = os.environ.get("CXX") or shutil.which("g++") or shutil.which("c++")
    if not compiler:
        pytest.skip("no C++ compiler")
    exe = LAB / "build" / f8lab.which() / "csim"
    exe.parent.mkdir(parents=True, exist_ok=True)
    source = LAB / f8lab.which() / "smooth3.cpp"
    flags = ["-std=c++14", "-Wall", "-Wextra", "-Wno-unknown-pragmas", "-Wno-unused-label", f"-I{LAB / 'hls'}"]
    subprocess.run([compiler, *flags, str(source), str(LAB / "hls" / "tb_smooth3.cpp"), "-o", str(exe)], check=True)
    run = subprocess.run([str(exe)], capture_output=True, text=True, check=False)
    print(run.stdout)
    assert run.returncode == 0, "C simulation: " + run.stdout.strip().splitlines()[-1]


@pytest.mark.parametrize("route", ["../two-bugs/solution/smooth3.sv", "../routes/rtl/smooth3_amaranth.v"], ids=["by-hand", "amaranth"])
def test_rtl_routes(route):
    f8lab.run(LAB, "sv", "smooth3", [route], "test_smooth3", tag=Path(route).stem + Path(route).suffix[1:])
