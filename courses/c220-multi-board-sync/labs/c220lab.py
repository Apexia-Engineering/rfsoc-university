# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Shared runner for the 220 HDL labs: one cocotb test module, run on the SystemVerilog design in
Icarus and on the VHDL design in GHDL.

C220_SRC (rtl or solution) chooses the folder the design comes from, as in the F2 labs. A file
missing from solution/ is taken from rtl/, and the two-board wrappers always come from tb/.
"""
from __future__ import annotations

import os
from pathlib import Path

LANGS = ("sv", "vhdl")


def source(lab: Path, name: str) -> Path:
    for folder in (os.environ.get("C220_SRC", "rtl"), "rtl", "tb"):
        path = lab / folder / name
        if path.exists():
            return path
    raise FileNotFoundError(name)


def run(lab: Path, lang: str, files: list[str], top: str, test_module: str) -> None:
    from cocotb_tools.runner import get_runner

    ext = {"sv": ".sv", "vhdl": ".vhd"}[lang]
    sim = {"sv": "icarus", "vhdl": "ghdl"}[lang]
    args = ["-g2012"] if lang == "sv" else ["--std=08"]
    build = lab / "build" / os.environ.get("C220_SRC", "rtl") / lang
    runner = get_runner(sim)
    runner.build(sources=[source(lab, f + ext) for f in files], hdl_toplevel=top, build_dir=build,
                 build_args=args, timescale=("1ns", "1ps") if lang == "sv" else None, always=True)
    runner.test(hdl_toplevel=top, test_module=test_module, test_dir=lab / "tests", build_dir=build,
                test_args=["--std=08", f"--workdir={build}"] if lang == "vhdl" else [],
                results_xml=str(build / "results.xml"))
