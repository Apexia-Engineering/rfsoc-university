# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Shared runner for the 230 labs: one SystemVerilog design, one cocotb test, Icarus Verilog.

Each lab keeps the files you edit in rtl/ and the reference answers in solution/.

    make test       your design: the files in rtl/
    make solution   the reference: solution/ first, then rtl/ for files you were given
    make check      what CI runs: the solution passes, the starter fails
"""
from __future__ import annotations

import os
from pathlib import Path


def source(lab: Path, name: str) -> Path:
    for folder in (os.environ.get("C230_SRC", "rtl"), "rtl"):
        path = lab / folder / f"{name}.sv"
        if path.exists():
            return path
    raise FileNotFoundError(f"{name}.sv is in neither solution/ nor rtl/")


def run(test_file, sources, toplevel, test_module, parameters=None, tag="", testcase=None, extra_env=None):
    """Build `sources` with Icarus and run the cocotb tests in `test_module` on `toplevel`."""
    from cocotb_tools.runner import get_runner

    lab = Path(test_file).resolve().parent.parent
    build_dir = lab / "build" / os.environ.get("C230_SRC", "rtl") / (tag or toplevel)
    runner = get_runner("icarus")
    runner.build(
        sources=[source(lab, s) for s in sources],
        hdl_toplevel=toplevel,
        build_dir=build_dir,
        build_args=["-g2012"],
        parameters=parameters or {},
        timescale=("1ns", "1ps"),
        always=True,
    )
    runner.test(
        hdl_toplevel=toplevel,
        test_module=test_module,
        test_dir=lab / "tests",
        build_dir=build_dir,
        testcase=testcase,
        extra_env=extra_env or {},
        results_xml=str(build_dir / "results.xml"),
    )


def pack(values, width: int) -> int:
    """Lane 0 in the lowest bits: the order the RF-ADC uses."""
    mask, word = (1 << width) - 1, 0
    for k, v in enumerate(values):
        word |= (int(v) & mask) << (k * width)
    return word


def unpack(word: int, lanes: int, width: int, signed: bool = True) -> list[int]:
    mask, half = (1 << width) - 1, 1 << (width - 1)
    out = [(word >> (k * width)) & mask for k in range(lanes)]
    return [v - (mask + 1) if signed and v >= half else v for v in out]
