# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Shared pytest runner for the F2 VHDL labs.

Each lab keeps the file you edit in rtl/ and, when the lab is an exercise, the
reference answer in solution/. The tests are the same either way:

    make test        your design: the files in rtl/
    make solution    the reference: solution/ first, then rtl/ for given files
    make check       what CI runs: the solution must pass and the starter must fail

F2_SRC (rtl or solution) chooses the folder. A source missing from solution/ is
taken from rtl/, so files the lab gives you live only in rtl/. A source named
"../other-lab/rtl/file.vhd" is taken from that lab as it is.
"""
from __future__ import annotations

import os
from pathlib import Path


def source(lab: Path, name: str) -> Path:
    if name.startswith("../"):  # a file from another lab, used as it is
        return (lab / name).resolve()
    which = os.environ.get("F2_SRC", "rtl")
    for folder in (which, "rtl"):
        path = lab / folder / name
        if path.exists():
            return path
    raise FileNotFoundError(f"{name} is in neither {which}/ nor rtl/")


def run(
    lab: Path,
    sources: list[str],
    toplevel: str,
    test_module: str,
    parameters: dict | None = None,
    tag: str = "",
    testcase: str | list[str] | None = None,
) -> None:
    """Build `sources` with GHDL (VHDL-2008) and run the cocotb tests in `test_module`.

    `testcase` limits the run to the named tests, for a test module that covers
    more than one design.
    """
    from cocotb_tools.runner import get_runner

    which = os.environ.get("F2_SRC", "rtl")
    build_dir = lab / "build" / which / (tag or toplevel)
    runner = get_runner("ghdl")
    runner.build(
        sources=[source(lab, s) for s in sources],
        hdl_toplevel=toplevel,
        build_dir=build_dir,
        build_args=["--std=08"],
        always=True,
    )
    runner.test(
        hdl_toplevel=toplevel,
        test_module=test_module,
        test_dir=lab / "tests",
        build_dir=build_dir,
        test_args=["--std=08", f"--workdir={build_dir}"],
        parameters=parameters or {},
        testcase=testcase,
        results_xml=str(build_dir / "results.xml"),
    )
