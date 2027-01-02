#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Run the Python half of a CASPER build for the RFSoC 4x2, without MATLAB and without Vivado.

    source ~/casper/mlib_devel/startsg ~/casper/mlib_devel/startsg.local
    python dryrun.py

A CASPER build has three parts: MATLAB describes the design in a file called jasper.per, Python
turns that into top-level Verilog, an address map and constraints, and Vivado builds it. This
script writes the jasper.per MATLAB would write for the platform tutorial, runs CASPER's own
Python on it, and checks what comes out. It takes seconds, and it finds a broken Python
environment, a broken clone or an unknown board before you open MATLAB. Standard library only.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

NAME = "s5_dry_run"
PL_MHZ, CLK_MHZ = 122.88, 245.76           # the two clock rates in the 4x2's platform block
REGISTERS = [("ain", "From Processor"), ("bin", "From Processor"), ("counter_ctrl", "From Processor"),
             ("counter_value", "To Processor"), ("sum_a_b", "To Processor")]
# Five registers, then the sys block every CASPER design has: what the address map must be.
MAP = {"ain": 0xA0000000, "bin": 0xA0000004, "counter_ctrl": 0xA0000008, "counter_value": 0xA000000C, "sum_a_b": 0xA0000010,
       "sys_board_id": 0xA0000020, "sys_rev": 0xA0000024, "sys_rev_rcs": 0xA000002C, "sys_scratchpad": 0xA0000030,
       "sys_clkcounter": 0xA0000034}


def periph_file() -> str:
    """The yellow blocks of the platform tutorial, as gen_block_file.m would list them."""
    def block(name: str, **fields) -> str:
        rows = {"name": name, "fullpath": f"{NAME}/{name}", **fields}
        return f"  {NAME}/{name}:\n" + "".join(f"    {k}: {v}\n" for k, v in rows.items())

    text = "yellow_blocks:\n" + block("RFSoC4x2", tag="xps:xsg", hw_sys="rfsoc4x2:xczu48dr", clk_src="adc_clk", clk_rate=CLK_MHZ,
                                      pl_clk_rate=PL_MHZ, sample_period=1, synthesis_tool="XST")
    for name, direction in REGISTERS:
        text += block(name, tag="xps:sw_reg", io_dir=direction, io_delay=0, init_val=0, sample_period=1, names="reg",
                      bitwidths=32, bin_pts=0, arith_types=0, sim_port="on", show_format="off")
    text += f"user_modules:\n  {NAME}:\n    clock: clk\n    clock_enable: ce\n    ports:\n"
    for name, direction in REGISTERS:
        text += f"      - {NAME}_{name}_user_data_{'out' if direction == 'From Processor' else 'in'}\n"
    return text + "    sources:\n"


def read_map(core_info: str) -> dict[str, int]:
    """core_info.tab: name, access, address and size in hex, one register a line."""
    return {row[0]: int(row[2], 16) for row in map(str.split, core_info.splitlines()) if len(row) == 4}


def fabric_mhz(top_v: str, pl_mhz: float = PL_MHZ) -> tuple[float, float]:
    """The MMCM's oscillator and output, from the settings Python chose for it."""
    mult, div, pre = (float(re.search(rf"\.{k}\(([\d.]+)\)", top_v).group(1)) for k in ("MULTIPLY", "DIVIDE", "DIVCLK"))
    return pl_mhz * mult / pre, pl_mhz * mult / pre / div


def dry_run(mlib: Path, build: Path, python: str = sys.executable) -> tuple[int, str, float]:
    shutil.rmtree(build, ignore_errors=True)
    build.mkdir(parents=True)
    (build / "jasper.per").write_text(periph_file())
    model = build.parent / f"{NAME}.slx"
    model.touch()                                       # the flow only takes its name from the model here
    env = {**os.environ, "MLIB_DEVEL_PATH": str(mlib), "HDL_ROOT": str(mlib / "jasper_library/hdl_sources")}
    t0 = time.monotonic()
    run = subprocess.run([python, str(mlib / "jasper_library/exec_flow.py"), "-m", str(model), "--middleware"],
                         cwd=build.parent, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return run.returncode, run.stdout.decode(errors="replace"), time.monotonic() - t0


def main() -> int:
    mlib = os.environ.get("MLIB_DEVEL_PATH")
    if not mlib:
        print("MLIB_DEVEL_PATH is not set. Source startsg first, as the top of this file shows.")
        return 2
    build = Path("build") / NAME
    code, log, seconds = dry_run(Path(mlib), build.resolve())
    if code:
        print("\n".join(log.splitlines()[-6:]))
        print(f"\nCASPER's Python stopped after {seconds:.0f} s. The last line above says why.")
        return 1
    got = read_map((build / "core_info.tab").read_text())
    vco, clk = fabric_mhz((build / "top.v").read_text())
    print(f"CASPER's Python ran in {seconds:.0f} s")
    for name, addr in MAP.items():
        print(f"{'ok  ' if got.get(name) == addr else 'FAIL'} {name:<15} 0x{got.get(name, 0):08x}")
    print(f"{'ok  ' if abs(clk - CLK_MHZ) < 1e-6 else 'FAIL'} fabric clock    {clk:g} MHz, oscillator {vco:g} MHz")
    return 0 if abs(clk - CLK_MHZ) < 1e-6 and all(got.get(n) == a for n, a in MAP.items()) else 1


if __name__ == "__main__":
    sys.exit(main())
