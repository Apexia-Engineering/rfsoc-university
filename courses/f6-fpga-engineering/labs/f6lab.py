# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Shared helpers for the F6 labs: simulate a design, and synthesize it with free tools.

Each lab keeps the files you edit in rtl/ and, when the lab is an exercise, the
reference answer in solution/. Most labs come in VHDL and in SystemVerilog.

    F6_SRC = rtl or solution     which folder the tests use
    F6_HDL = vhdl or sv          which language

A file missing from solution/ is taken from rtl/, so files the lab gives you
live only in rtl/. A name that starts with "../" is taken as it is.

Synthesis needs Yosys. `pip install yowasp-yosys` gives you one that runs
anywhere Python does. VHDL goes through `ghdl --synth` first, which writes the
Verilog that Yosys reads.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path

SUFFIX = {"vhdl": ".vhd", "sv": ".sv"}


def hdl() -> str:
    return os.environ.get("F6_HDL", "vhdl")


def source(lab: Path, name: str) -> Path:
    """Find a source. `name` has no suffix when the file exists in both languages."""
    if not Path(name).suffix:
        name += SUFFIX[hdl()]
    if name.startswith("../"):
        return (lab / name).resolve()
    which = os.environ.get("F6_SRC", "rtl")
    for folder in (which, "rtl"):
        path = lab / folder / name
        if path.exists():
            return path
    raise FileNotFoundError(f"{name} is in neither {which}/ nor rtl/")


def build_root(lab: Path, tag: str) -> Path:
    path = lab / "build" / os.environ.get("F6_SRC", "rtl") / hdl() / tag
    path.mkdir(parents=True, exist_ok=True)
    return path


def cells_sim() -> Path:
    """Yosys's simulation models of the FPGA's cells: what Vivado's UNISIM library is to Vivado."""
    try:
        import yowasp_yosys
        return Path(yowasp_yosys.__file__).parent / "share" / "xilinx" / "cells_sim.v"
    except ImportError:
        tool = shutil.which("yosys-config")
        if not tool:
            raise SystemExit("Yosys is not installed. In your virtual environment: pip install yowasp-yosys") from None
        return Path(subprocess.check_output([tool, "--datdir"], text=True).strip()) / "xilinx" / "cells_sim.v"


def run_gates(lab: Path, netlist: Path, toplevel: str, test_module: str, tag: str = "",
              testcase: str | list[str] | None = None) -> None:
    """Run the same cocotb tests on a synthesized netlist, whatever language it came from."""
    from cocotb_tools.runner import get_runner

    build_dir = build_root(lab, tag or toplevel) / "gates"
    runner = get_runner("icarus")
    runner.build(sources=[netlist, cells_sim()], hdl_toplevel=toplevel, build_dir=build_dir,
                 build_args=["-g2012"], timescale=("1ns", "1ps"), always=True)
    runner.test(hdl_toplevel=toplevel, test_module=test_module, test_dir=lab / "tests", build_dir=build_dir,
                testcase=testcase, results_xml=str(build_dir / "results.xml"))


def run(lab: Path, sources: list[str], toplevel: str, test_module: str, parameters: dict | None = None,
        tag: str = "", testcase: str | list[str] | None = None) -> None:
    """Simulate `toplevel` with the cocotb tests in `test_module`: GHDL for VHDL, Icarus for SystemVerilog."""
    from cocotb_tools.runner import get_runner

    vhdl = hdl() == "vhdl"
    build_dir = build_root(lab, tag or toplevel) / "sim"
    runner = get_runner("ghdl" if vhdl else "icarus")
    runner.build(
        sources=[source(lab, s) for s in sources],
        hdl_toplevel=toplevel,
        build_dir=build_dir,
        build_args=["--std=08"] if vhdl else ["-g2012"],
        parameters={} if vhdl else (parameters or {}),
        timescale=None if vhdl else ("1ns", "1ps"),
        always=True,
    )
    runner.test(
        hdl_toplevel=toplevel,
        test_module=test_module,
        test_dir=lab / "tests",
        build_dir=build_dir,
        test_args=["--std=08", f"--workdir={build_dir}"] if vhdl else [],
        parameters=(parameters or {}) if vhdl else {},
        testcase=testcase,
        results_xml=str(build_dir / "results.xml"),
    )


def yosys() -> str:
    for name in ("yosys", "yowasp-yosys"):
        if shutil.which(name):
            return name
    raise SystemExit("Yosys is not installed. In your virtual environment: pip install yowasp-yosys")


def _run(cmd: list[str], log: Path) -> str:
    r = subprocess.run(cmd, capture_output=True, text=True)
    log.write_text(r.stdout + r.stderr, encoding="utf-8")
    if r.returncode:
        raise SystemExit(f"{cmd[0]} failed, see {log}\n{(r.stdout + r.stderr)[-2000:]}")
    return r.stdout + r.stderr


def to_verilog(files: list[Path], top: str, out: Path, parameters: dict | None = None) -> Path:
    """VHDL in, one Verilog file out, through GHDL's synthesis."""
    log = out.with_suffix(".ghdl.log")
    # --latches: GHDL refuses to build a latch unless told to. Vivado builds it with a warning.
    cmd = ["ghdl", "--synth", "--std=08", "--latches", f"--workdir={out.parent}", "--out=verilog",
           *[f"-g{k}={v}" for k, v in (parameters or {}).items()], *map(str, files), "-e", top]
    r = subprocess.run(cmd, capture_output=True, text=True)
    log.write_text(r.stderr, encoding="utf-8")
    if r.returncode:
        raise SystemExit(f"ghdl --synth failed:\n{r.stderr[-2000:]}")
    out.write_text(r.stdout, encoding="utf-8")
    return out


def synth(files: list[Path], top: str, out: Path, parameters: dict | None = None,
          io: bool = False, verilog_out: bool = False, options: str = "") -> Path:
    """Map a design to UltraScale+ cells with Yosys. Returns the path of the JSON netlist.

    `io` adds IBUF, OBUF and BUFG cells, as a top level has. `verilog_out` also
    writes the netlist as Verilog, for gate-level simulation.
    """
    out.mkdir(parents=True, exist_ok=True)
    read, chparam = [], ""
    vhd = [f for f in files if f.suffix == ".vhd"]
    if vhd:
        read.append(f"read_verilog {os.path.relpath(to_verilog(vhd, top, out / f'{top}.v', parameters))}")
    for f in files:
        if f.suffix != ".vhd":
            read.append(f"read_verilog -sv {os.path.relpath(f)}")
    if parameters and not vhd:
        chparam = " ".join(f"-set {k} {v}" for k, v in parameters.items())
        chparam = f"chparam {chparam} {top}; "
    js = out / f"{top}.json"
    pads = "" if io else "-noiopad -noclkbuf "
    script = (f"{'; '.join(read)}; {chparam}synth_xilinx -family xcup -flatten {pads}{options} -top {top}; "
              f"write_json {os.path.relpath(js)}")
    if verilog_out:
        script += f"; write_verilog -noattr {os.path.relpath(out / f'{top}_netlist.v')}"
    _run([yosys(), "-p", script], out / "yosys.log")
    return js


def yosys_warnings(out: Path) -> list[str]:
    """The distinct warnings of the last synth() in `out`."""
    text = (out / "yosys.log").read_text(encoding="utf-8")
    return sorted(set(re.findall(r"^(?:Warning|.*?: Warning): .*$", text, re.M)))
