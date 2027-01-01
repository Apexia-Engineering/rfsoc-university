# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Shared helpers for the 210 labs: find your file, and run one cocotb test in two languages.

    lab = c210lab.load(__file__, "mismatch")        your work/mismatch.py, or solution/mismatch.py
    c210lab.run(__file__, hdl, ["nco_ch"], "nco_ch", "tb_nco_ch", parameters={"ACC_W": 32})

C210_SRC chooses the folder (the Makefile sets it) and C210_HDL limits the languages.
HDL sources are named without an extension. "../frac-delay/rtl/cfir" is a file from another lab.
"""
from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path
from types import ModuleType

EXT = {"vhdl": ".vhd", "verilog": ".sv"}
SIM = {"vhdl": "ghdl", "verilog": "icarus"}


def load(test_file: str | Path, name: str) -> ModuleType:
    """Import work/<name>.py or solution/<name>.py, whichever this run is testing."""
    lab = Path(test_file).resolve().parent.parent
    folder = os.environ.get("C210_SRC", "work")
    path = lab / folder / f"{name}.py"
    if not path.exists():
        path = lab / f"{name}.py"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def hdls() -> list[str]:
    """The languages to test: both, unless C210_HDL (make HDL=...) names one."""
    which = os.environ.get("C210_HDL", "all")
    if which in ("", "all", "python"):
        return ["vhdl", "verilog"]
    if which not in EXT:
        raise ValueError(f"HDL must be vhdl, verilog or all, not {which!r}")
    return [which]


def source(lab: Path, name: str, hdl: str) -> Path:
    if name.startswith("../"):
        return (lab / (name + EXT[hdl])).resolve()
    which = os.environ.get("C210_SRC", "rtl")
    for folder in (which, "rtl"):
        path = lab / folder / (name + EXT[hdl])
        if path.exists():
            return path
    raise FileNotFoundError(f"{name}{EXT[hdl]} is in neither {which}/ nor rtl/")


def run(
    test_file: str | Path,
    hdl: str,
    sources: list[str],
    toplevel: str,
    test_module: str,
    parameters: dict[str, int] | None = None,
    tag: str = "",
    extra_env: dict[str, str] | None = None,
) -> None:
    """Build `sources` and run every cocotb test in tests/<test_module>.py on them."""
    from cocotb_tools.runner import get_runner

    lab = Path(test_file).resolve().parent.parent
    which = os.environ.get("C210_SRC", "rtl")
    build_dir = lab / "build" / which / hdl / (tag or toplevel)
    parameters = parameters or {}
    vhdl = hdl == "vhdl"
    runner = get_runner(SIM[hdl])
    runner.build(
        sources=[source(lab, s, hdl) for s in sources],
        hdl_toplevel=toplevel,
        build_dir=build_dir,
        build_args=["--std=08"] if vhdl else ["-g2012"],
        # Icarus fixes parameters when it compiles, GHDL reads generics when it runs.
        parameters={} if vhdl else parameters,
        timescale=None if vhdl else ("1ns", "1ps"),
        always=True,
    )
    runner.test(
        hdl_toplevel=toplevel,
        test_module=test_module,
        test_dir=lab / "tests",
        build_dir=build_dir,
        test_args=["--std=08", f"--workdir={build_dir}"] if vhdl else [],
        parameters=parameters if vhdl else {},
        extra_env=extra_env or {},
        results_xml=str(build_dir / "results.xml"),
    )
