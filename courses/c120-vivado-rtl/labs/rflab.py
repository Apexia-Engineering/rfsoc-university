# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Shared helpers for the labs of 120 modules 11 to 16.

run()    build a design and run one cocotb test file on it. VHDL runs on GHDL, Verilog on Icarus.
depth()  synthesize with Yosys and measure the longest path between registers, in cells.

Both languages use the same file names, ports and parameters, so one test covers both.
RFLAB_SRC picks the folder: rtl (your files) or solution (the reference answer). A file that is
missing from solution/ is taken from rtl/, from hdl/, or from tb/ for wrappers only the tests need.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

EXT = {"vhdl": ".vhd", "v": ".v"}


def languages() -> list[str]:
    want = os.environ.get("RFLAB_HDL", "both")
    want = {"sv": "v"}.get(want, want)          # modules 1 to 5 call it sv, and both words work here
    if want in ("", "both"):
        return ["v", "vhdl"]
    if want not in EXT:
        raise SystemExit(f"HDL must be v, vhdl or both, not {want!r}")
    return [want]


def source(lab: Path, name: str, hdl: str) -> Path:
    for folder in (os.environ.get("RFLAB_SRC", "rtl"), "rtl", "hdl", "tb"):
        path = lab / folder / (name + EXT[hdl])
        if path.exists():
            return path
    raise FileNotFoundError(f"{name}{EXT[hdl]} is in neither {os.environ.get('RFLAB_SRC', 'rtl')}/ nor rtl/, hdl/ or tb/")


def run(lab: Path, hdl: str, names: list[str], top: str, module: str, parameters: dict | None = None,
        tests: str | None = None) -> None:
    from cocotb_tools.runner import get_runner

    parameters = parameters or {}
    tag = "_".join([module, top, *(f"{k}{v}" for k, v in parameters.items())])
    build = lab / "build" / os.environ.get("RFLAB_SRC", "rtl") / hdl / tag
    vhdl = hdl == "vhdl"
    runner = get_runner("ghdl" if vhdl else "icarus")
    runner.build(sources=[source(lab, n, hdl) for n in names], hdl_toplevel=top, build_dir=build,
                 build_args=["--std=08"] if vhdl else ["-g2005", "-Wall"],
                 parameters={} if vhdl else parameters,
                 timescale=None if vhdl else ("1ns", "1ps"), always=True)
    runner.test(hdl_toplevel=top, test_module=module, test_dir=lab / "tests", build_dir=build,
                test_args=["--std=08", f"--workdir={build}"] if vhdl else [],
                parameters=parameters if vhdl else {}, test_filter=tests,
                results_xml=str(build / "results.xml"))


# ------------------------------------------------------------------ logic depth with Yosys
def yosys() -> str:
    beside = str(Path(sys.executable).parent / "yowasp-yosys")
    for c in ("yosys", "yowasp-yosys", beside):
        if shutil.which(c):
            return c
    raise RuntimeError("Yosys is not installed. Run: pip install yowasp-yosys")


def netlist(lab: Path, hdl: str, names: list[str], top: str, parameters: dict | None = None) -> dict:
    """The design as UltraScale+ cells, flattened, from Yosys's JSON."""
    parameters = parameters or {}
    tag = "_".join([top, *(f"{k}{v}" for k, v in parameters.items())])
    work = lab / "build" / "yosys" / os.environ.get("RFLAB_SRC", "rtl") / hdl / tag
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    paths = [source(lab, n, hdl) for n in names]
    if hdl == "vhdl":
        out = subprocess.run(["ghdl", "--synth", "--std=08", "--out=verilog",
                              *(f"-g{k}={v}" for k, v in parameters.items()), *map(str, paths), "-e", top],
                             capture_output=True, text=True, cwd=work)
        if out.returncode:
            raise RuntimeError(out.stderr)
        (work / "netlist.v").write_text(out.stdout)
        script = "read_verilog netlist.v; "
    else:
        for p in paths:
            shutil.copy(p, work)
        script = f"read_verilog {' '.join(p.name for p in paths)}; "
        script += "".join(f"chparam -set {k} {v} {top}; " for k, v in parameters.items())
    script += f"synth_xilinx -family xcup -noiopad -flatten -top {top}; write_json net.json"
    done = subprocess.run([yosys(), "-q", "-p", script], capture_output=True, text=True, cwd=work)
    if done.returncode:
        raise RuntimeError(done.stdout + done.stderr)
    return json.loads((work / "net.json").read_text())["modules"][top]


def depth(module: dict) -> dict:
    """Longest path from register to register: how many LUTs and how many carry blocks it passes.

    A LUT or a wide multiplexer is one level. Yosys writes UltraScale+ carry chains as 4-bit
    blocks, so two of them are one CARRY8. The path is the one with the most LUTs; a carry block
    breaks a tie."""
    drivers, cells = {}, module["cells"]
    for name, c in cells.items():
        kind = c["type"]
        if not (kind.startswith(("LUT", "INV", "CARRY", "MUXF"))):
            continue
        outs = [p for p, d in c["port_directions"].items() if d == "output"]
        for p in outs:
            for bit in c["connections"][p]:
                drivers[bit] = name
    memo: dict[str, tuple[int, int]] = {}
    sys.setrecursionlimit(20000)

    def cost(name: str) -> tuple[int, int]:
        if name in memo:
            return memo[name]
        c = cells[name]
        memo[name] = (0, 0)                     # breaks a loop, which a clean design does not have
        best = (0, 0)
        for p, d in c["port_directions"].items():
            if d == "input":
                for bit in c["connections"][p]:
                    if bit in drivers and drivers[bit] != name:
                        best = max(best, cost(drivers[bit]))
        carry = c["type"].startswith("CARRY")
        memo[name] = (best[0] + (not carry), best[1] + carry)
        return memo[name]

    worst = max((cost(n) for n in set(drivers.values())), default=(0, 0))
    count: dict[str, int] = defaultdict(int)
    for c in cells.values():
        t = c["type"]
        count["lut" if t.startswith("LUT") else "ff" if t.startswith("FD") else "carry4" if t == "CARRY4" else t] += 1
    return {"luts_in_path": worst[0], "carry8_in_path": -(-worst[1] // 2), "lut": count["lut"],
            "ff": count["ff"], "dsp": count["DSP48E2"]}
