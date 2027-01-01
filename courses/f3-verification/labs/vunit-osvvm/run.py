#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F3 module 5: run tb_packet_sum with VUnit on GHDL.

    python3 run.py                     every test case, with and without stalls (your tests/ folder)
    python3 run.py --list              the names, without running anything
    python3 run.py -v "*covered*"      matching tests only, with everything they print
    F3_TB=solution python3 run.py      the reference testbench
    F3_DUT=path/to/packet_sum.vhd      another copy of the design: grade.py plants its bugs this way
"""
import os
from pathlib import Path

from vunit import VUnit

LAB = Path(__file__).resolve().parent
dut = Path(os.environ.get("F3_DUT", LAB.parent / "architecture" / "rtl" / "packet_sum.vhd"))
tb = LAB / os.environ.get("F3_TB", "tests") / "tb_packet_sum.vhd"

vu = VUnit.from_argv(compile_builtins=False)
vu.add_vhdl_builtins()               # checks, queues, logging, the test runner
vu.add_verification_components()     # ready-made AXI4-Stream source and sink
vu.add_osvvm()                       # CoveragePkg and RandomPkg

lib = vu.add_library("lib")
lib.add_source_files([dut, tb])

bench = lib.test_bench("tb_packet_sum")
bench.add_config("no_stalls", generics={"GAP_PERCENT": 0, "STALL_PERCENT": 0})
bench.add_config("stalls", generics={"GAP_PERCENT": 30, "STALL_PERCENT": 60})

vu.set_compile_option("ghdl.a_flags", ["--std=08"])
vu.set_sim_option("ghdl.elab_flags", ["--std=08"])
vu.main()
