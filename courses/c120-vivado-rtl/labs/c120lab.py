# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Shared helpers for the labs of 120 modules 1 to 5.

    C120_SRC = rtl or solution     whose version of the files you edit
    C120_HDL = vhdl or sv          which language

A file missing from solution/ is taken from the lab itself, so files you are given live in one
place only. Both languages use the same names, ports and generics, so one test covers both.
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from types import ModuleType

LABS = Path(__file__).resolve().parent
SUFFIX = {"vhdl": ".vhd", "sv": ".sv"}


def hdl() -> str:
    return os.environ.get("C120_HDL", "vhdl")


def which() -> str:
    return os.environ.get("C120_SRC", "rtl")


def source(lab: Path, name: str) -> Path:
    name = name if Path(name).suffix else name + SUFFIX[hdl()]
    for folder in ((lab / "solution",) if which() == "solution" else ()) + (lab / "rtl", lab / "tests"):
        if (folder / name).exists():
            return folder / name
    raise FileNotFoundError(f"{name} is not in {lab.name}")


def python(lab: Path, name: str) -> ModuleType:
    """Import a Python file of the lab: yours, or the one in solution/."""
    path = lab / "solution" / name if which() == "solution" and (lab / "solution" / name).exists() else lab / name
    spec = importlib.util.spec_from_file_location(path.stem + "_" + which(), path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def run(lab: Path, sources: list[str], top: str, module: str, parameters: dict | None = None, tag: str = "") -> Path:
    """Simulate `top` with the cocotb tests in tests/<module>.py. Returns the build folder."""
    from cocotb_tools.runner import get_runner

    vhdl, parameters = hdl() == "vhdl", parameters or {}
    build = lab / "build" / which() / hdl() / (tag or module)
    runner = get_runner("ghdl" if vhdl else "icarus")
    runner.build(sources=[source(lab, s) for s in sources], hdl_toplevel=top, build_dir=build,
                 build_args=["--std=08"] if vhdl else ["-g2012"], parameters={} if vhdl else parameters,
                 timescale=None if vhdl else ("1ns", "1ps"), always=True)
    runner.test(hdl_toplevel=top, test_module=module, test_dir=lab / "tests", build_dir=build,
                test_args=["--std=08", f"--workdir={build}"] if vhdl else [],
                parameters=parameters if vhdl else {}, results_xml=str(build / "results.xml"))
    return build


def yosys() -> str:
    for c in ("yosys", "yowasp-yosys", str(Path(sys.executable).parent / "yowasp-yosys")):
        if shutil.which(c):
            return c
    raise SystemExit("Yosys is not installed. In your virtual environment: pip install yowasp-yosys")


def cells(files: list[Path], top: str, work: Path, parameters: dict | None = None, top_vhdl: str = "") -> dict[str, int]:
    """Count the UltraScale+ cells Yosys maps a design to: registers, LUTs, block RAM, DSP.

    When a Verilog top level holds a VHDL entity, `top_vhdl` names the entity."""
    work.mkdir(parents=True, exist_ok=True)
    parameters, read = parameters or {}, []
    vhd = [f for f in files if f.suffix == ".vhd"]
    if vhd:
        r = subprocess.run(["ghdl", "--synth", "--std=08", "--out=verilog", f"--workdir={work}",
                            *[f"-g{k}={v}" for k, v in parameters.items()], *map(str, vhd), "-e", top_vhdl or top],
                           capture_output=True, text=True, check=False)
        if r.returncode:
            raise RuntimeError(r.stderr)
        (work / "from_vhdl.v").write_text(r.stdout)
        read.append("read_verilog from_vhdl.v")
    for f in files:
        if f.suffix != ".vhd":
            if f.resolve().parent != work.resolve():
                shutil.copy(f, work)
            read.append(f"read_verilog -sv {f.name}")
    if parameters and not vhd:
        read.append("chparam " + " ".join(f"-set {k} {v}" for k, v in parameters.items()) + f" {top}")
    script = "; ".join([*read, f"synth_xilinx -family xcup -noiopad -noclkbuf -flatten -top {top}", "write_json net.json"])
    r = subprocess.run([yosys(), "-q", "-p", script], capture_output=True, text=True, cwd=work, check=False)
    if r.returncode:
        raise RuntimeError(r.stdout[-2000:] + r.stderr)
    kinds = [c["type"] for c in json.loads((work / "net.json").read_text())["modules"][top]["cells"].values()]

    def total(rx: str) -> int:
        return sum(1 for k in kinds if re.fullmatch(rx, k))

    return {"registers": total(r"FD[RSCP]E"), "luts": total(r"LUT[1-6]|INV"), "ramb36": total(r"RAMB36E2"),
            "ramb18": total(r"RAMB18E2"), "dsp": total(r"DSP48E2")}


def xdc_pins(text: str) -> dict[str, tuple[str, str]]:
    """{port: (pin, I/O standard)} from the set_property -dict lines these labs use."""
    rx = r"^set_property -dict \{PACKAGE_PIN (\w+) IOSTANDARD (\w+)\} \[get_ports \{?(\w+(?:\[\d+\])?)\}?\]"
    return {port: (pin, std) for pin, std, port in re.findall(rx, text, re.M)}
