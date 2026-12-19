#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F2 module 16: run tb_fifo with VUnit on GHDL.

    python3 run.py                 every test case, both FIFO depths (your rtl/tb_fifo.vhd)
    python3 run.py --list          the test names, without running them
    python3 run.py "*overflow*"    only matching tests
    F2_SRC=solution python3 run.py the reference testbench instead
"""
import os
from pathlib import Path

from vunit import VUnit

LAB = Path(__file__).resolve().parent
tb_dir = LAB / os.environ.get("F2_SRC", "rtl")
if not (tb_dir / "tb_fifo.vhd").exists():
    tb_dir = LAB / "rtl"

vu = VUnit.from_argv(compile_builtins=False)
vu.add_vhdl_builtins()  # check_equal, queues, the test runner
vu.add_osvvm()          # RandomPkg, CoveragePkg and the rest of OSVVM

lib = vu.add_library("lib")
lib.add_source_files(LAB / "rtl" / "fifo_sync.vhd")
lib.add_source_files(tb_dir / "tb_fifo.vhd")

tb = lib.test_bench("tb_fifo")
for depth in (4, 16):
    tb.add_config(name=f"depth_{depth}", generics={"DEPTH": depth})

vu.set_compile_option("ghdl.a_flags", ["--std=08"])
vu.set_sim_option("ghdl.elab_flags", ["--std=08"])
vu.main()
