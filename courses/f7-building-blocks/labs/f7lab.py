# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Shared helpers for the F7 labs: one cocotb test, both languages, and a resource count.

Every design in this course comes in VHDL and in SystemVerilog with the same name, ports and
parameters, so one test file covers both:

    import pytest, f7lab

    @pytest.mark.parametrize("hdl", f7lab.languages())
    def test_my_block(hdl):
        f7lab.run(LAB, hdl, ["my_block"], "my_block", "test_my_block", parameters={"WIDTH": 8})

`make test HDL=vhdl` or `HDL=sv` limits the run to one language (F7_HDL in the environment).
F7_SRC picks the folder: rtl (your files) or solution (the reference answer). A file missing from
solution/ is taken from rtl/, and "../other-lab/rtl/name" is taken from that lab as it is.

`resources()` runs Yosys and returns how many LUTs, flip-flops, carry blocks, block RAMs and DSP
slices a design takes on an UltraScale+ part. Yosys is an open synthesizer, not Vivado: it makes
the same kinds of choices, but its counts differ in detail. The labs use it to check arithmetic
you did by hand, never to predict an exact Vivado number.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

EXT = {"vhdl": ".vhd", "sv": ".sv"}


def languages() -> list[str]:
    """The languages to test: both, unless F7_HDL (make HDL=...) names one."""
    want = os.environ.get("F7_HDL", "both")
    if want in ("", "both"):
        return ["vhdl", "sv"]
    if want not in EXT:
        raise SystemExit(f"HDL must be vhdl, sv or both, not {want!r}")
    return [want]


def source(lab: Path, name: str, hdl: str) -> Path:
    """Find a source file. `name` may leave out the extension."""
    if Path(name).suffix not in (".vhd", ".sv", ".v"):
        name += EXT[hdl]
    if name.startswith("../"):
        return (lab / name).resolve()
    for folder in (os.environ.get("F7_SRC", "rtl"), "rtl"):
        path = lab / folder / name
        if path.exists():
            return path
    raise FileNotFoundError(f"{name} is in neither {os.environ.get('F7_SRC', 'rtl')}/ nor rtl/ of {lab.name}")


def run(
    lab: Path,
    hdl: str,
    sources: list[str],
    toplevel: str,
    test_module: str,
    parameters: dict | None = None,
    tag: str = "",
    testcase: str | list[str] | None = None,
    waves: bool = False,
) -> None:
    """Build `sources` and run the cocotb tests in tests/<test_module>.py.

    VHDL runs on GHDL (VHDL-2008), SystemVerilog on Icarus Verilog (2012). `parameters` are the
    generics or parameters of the top level: integers only, so both languages take them.
    """
    from cocotb_tools.runner import get_runner

    parameters = parameters or {}
    name = tag or "_".join([toplevel, *(f"{k}{v}" for k, v in parameters.items())])
    build_dir = lab / "build" / os.environ.get("F7_SRC", "rtl") / hdl / name
    vhdl = hdl == "vhdl"
    runner = get_runner("ghdl" if vhdl else "icarus")
    runner.build(
        sources=[source(lab, s, hdl) for s in sources],
        hdl_toplevel=toplevel,
        build_dir=build_dir,
        build_args=["--std=08"] if vhdl else ["-g2012"],
        parameters={} if vhdl else parameters,
        timescale=None if vhdl else ("1ns", "1ps"),
        always=True,
        waves=waves,
    )
    runner.test(
        hdl_toplevel=toplevel,
        test_module=test_module,
        test_dir=lab / "tests",
        build_dir=build_dir,
        test_args=["--std=08", f"--workdir={build_dir}"] if vhdl else [],
        parameters=parameters if vhdl else {},
        testcase=testcase,
        waves=waves,
        results_xml=str(build_dir / "results.xml"),
    )


# ------------------------------------------------------------------ resource counts with Yosys

def yosys_command() -> list[str] | None:
    """The Yosys to use: one on the PATH, or the yowasp-yosys Python package. None if neither."""
    beside = Path(sys.executable).parent / "yowasp-yosys"
    for c in ("yosys", "yowasp-yosys", str(beside)):
        found = shutil.which(c)
        if found:
            return [found]
    return None


def _kind(cell: str) -> tuple[str, float] | None:
    """Map a primitive to what a utilization report counts, with its weight."""
    if cell.startswith("LUT"):
        return ("lut", 1)
    if cell in ("FDRE", "FDSE", "FDCE", "FDPE"):
        return ("ff", 1)
    if cell == "CARRY4":  # Yosys maps UltraScale+ carry to the older 4-bit block; two make a CARRY8
        return ("carry8", 0.5)
    if cell == "CARRY8":
        return ("carry8", 1)
    if cell.startswith("SRL"):
        return ("srl", 1)
    if cell.startswith("RAMB36"):
        return ("bram", 1)
    if cell.startswith("RAMB18"):
        return ("bram", 0.5)
    if cell.startswith("URAM288"):
        return ("uram", 1)
    if cell.startswith("DSP48"):
        return ("dsp", 1)
    # Distributed RAM primitives, by the number of LUTs each one fills
    ram = {"RAM32X1S": 1, "RAM32X1D": 2, "RAM64X1S": 1, "RAM64X1D": 2, "RAM128X1S": 2, "RAM128X1D": 4,
           "RAM256X1S": 4, "RAM256X1D": 8, "RAM512X1S": 8, "RAM32M": 4, "RAM64M": 4, "RAM32M16": 8, "RAM64M8": 8}
    for name, luts in ram.items():
        if cell == name or cell == name + "_1":
            return ("lutram", luts)
    return None


def resources(
    lab: Path,
    hdl: str,
    sources: list[str],
    toplevel: str,
    parameters: dict | None = None,
    flags: str = "",
    family: str = "xcup",
) -> dict:
    """Synthesize with Yosys for UltraScale+ and count: lut, lutram, srl, ff, carry8, bram, uram, dsp.

    `bram` counts 36 Kb blocks, so an 18 Kb block is 0.5, as in Vivado's utilization report.
    `cells` holds the raw primitive counts. VHDL goes through `ghdl --synth` first. Yosys packs
    pipeline registers into a DSP slice only for 7-series parts (family="xc7"), so the DSP lab
    checks that there; on UltraScale+ it maps the multiplier alone.
    """
    cmd = yosys_command()
    if cmd is None:
        raise RuntimeError("Yosys is not installed. Run: pip install yowasp-yosys")
    parameters = parameters or {}
    name = "_".join([toplevel, *(f"{k}{v}" for k, v in parameters.items()), *flags.split(), *([] if family == "xcup" else [family])])
    work = lab / "build" / "yosys" / os.environ.get("F7_SRC", "rtl") / hdl / name
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    paths = [source(lab, s, hdl) for s in sources]
    if hdl == "vhdl":
        gen = [f"-g{k}={v}" for k, v in parameters.items()]
        out = subprocess.run(
            ["ghdl", "--synth", "--std=08", "--out=verilog", "--latches", *gen, *map(str, paths), "-e", toplevel],
            capture_output=True, text=True, cwd=work)
        if out.returncode:
            raise RuntimeError(out.stderr)
        (work / "netlist.v").write_text(out.stdout)
        script = f"read_verilog netlist.v; hierarchy -top {toplevel}; "
    else:
        for p in paths:
            shutil.copy(p, work / p.name)
        script = f"read_verilog -sv {' '.join(p.name for p in paths)}; "
        if parameters:
            script += "chparam " + " ".join(f"-set {k} {v}" for k, v in parameters.items()) + f" {toplevel}; "
    script += f"synth_xilinx -family {family} -noiopad -flatten -top {toplevel} {flags}; tee -q -o stat.json stat -json"
    run_ = subprocess.run([*cmd, "-q", "-p", script], capture_output=True, text=True, cwd=work)
    if run_.returncode:
        raise RuntimeError(run_.stdout + run_.stderr)
    cells = json.loads((work / "stat.json").read_text())["design"]["num_cells_by_type"]
    total = {k: 0 for k in ("lut", "lutram", "srl", "ff", "carry8", "bram", "uram", "dsp")}
    for cell, n in cells.items():
        kind = _kind(cell)
        if kind:
            total[kind[0]] += n * kind[1]
    return {k: (int(v) if float(v).is_integer() else v) for k, v in total.items()} | {"cells": cells}


def show(rows: list[tuple[str, dict]]) -> None:
    """Print resource counts as a table."""
    keys = ["lut", "lutram", "srl", "ff", "carry8", "bram", "uram", "dsp"]
    head = ["LUT", "LUTRAM", "SRL", "FF", "CARRY8", "BRAM36", "URAM", "DSP"]
    wide = max(len(r[0]) for r in rows)
    print(f"{'design':<{wide}}  " + "  ".join(f"{h:>6}" for h in head))
    for label, r in rows:
        print(f"{label:<{wide}}  " + "  ".join(f"{r[k]:>6}" for k in keys))
