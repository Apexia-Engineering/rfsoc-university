# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Shared runner for the F4 labs: one cocotb test, two languages.

Every design exists in VHDL and in SystemVerilog, and both must match the same
Python model bit for bit. Each lab keeps the files you edit in rtl/ and, when
the lab is an exercise, the reference answers in solution/.

    make test [HDL=vhdl|verilog]   your design: the files in rtl/
    make solution                  the reference: solution/ first, then rtl/ for given files
    make check                     what CI runs: the solution passes, the starter fails

A test file calls it like this:

    import f4lab

    @pytest.mark.parametrize("hdl", f4lab.hdls())
    def test_nco(hdl):
        f4lab.run(__file__, hdl, ["nco"], "nco", "test_nco", parameters={"PHASE_W": 24})

Sources are named without an extension: "nco" means nco.vhd or nco.sv. A name
that starts with "../" is a file from another lab, used as it is, for example
"../fixed-point/solution/round_sat".
"""
from __future__ import annotations

import os
from pathlib import Path

EXT = {"vhdl": ".vhd", "verilog": ".sv"}
SIM = {"vhdl": "ghdl", "verilog": "icarus"}


def hdls() -> list[str]:
    """The languages to test: both, unless F4_HDL (make HDL=...) names one."""
    which = os.environ.get("F4_HDL", "all")
    if which in ("", "all"):
        return ["vhdl", "verilog"]
    if which not in EXT:
        raise ValueError(f"HDL must be vhdl, verilog or all, not {which!r}")
    return [which]


def source(lab: Path, name: str, hdl: str) -> Path:
    if name.startswith("../"):
        return (lab / (name + EXT[hdl])).resolve()
    which = os.environ.get("F4_SRC", "rtl")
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
    testcase: str | list[str] | None = None,
    extra_env: dict[str, str] | None = None,
) -> None:
    """Build `sources` and run the cocotb tests in `test_module` on them.

    `parameters` are generics in VHDL and parameters in SystemVerilog; use plain
    integers so both simulators accept them. `tag` keeps build folders apart when
    one design runs with several parameter sets. `testcase` limits the run to the
    named tests.
    """
    from cocotb_tools.runner import get_runner

    lab = Path(test_file).resolve().parent.parent
    which = os.environ.get("F4_SRC", "rtl")
    build_dir = lab / "build" / which / hdl / (tag or toplevel)
    parameters = parameters or {}
    files = [source(lab, s, hdl) for s in sources]
    runner = get_runner(SIM[hdl])
    vhdl = hdl == "vhdl"
    runner.build(
        sources=files,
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
        testcase=testcase,
        extra_env=extra_env or {},
        results_xml=str(build_dir / "results.xml"),
    )
