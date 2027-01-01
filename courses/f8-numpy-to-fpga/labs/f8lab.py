# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Shared helpers for the F8 labs.

Each exercise lab keeps the files you edit in work/ and the reference answer in
solution/. Files the lab gives you live in rtl/ or next to the Makefile. The
tests are the same for both:

    make test        your files in work/
    make solution    the reference in solution/
    make check       what CI runs: the solution must pass and the starter must fail

F8_SRC (work or solution) chooses the folder, and HDL (sv, vhdl or both)
chooses which language's version of a design is built.
"""
from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

LABS = Path(__file__).resolve().parent
GOLDEN = LABS / "golden-model"
VECTORS = GOLDEN / "vectors"


def which() -> str:
    return os.environ.get("F8_SRC", "work")


def hdls() -> list[str]:
    """The languages to run, from HDL=sv, vhdl or both."""
    hdl = os.environ.get("HDL", "sv").lower()
    if hdl == "both":
        return ["sv", "vhdl"]
    if hdl not in ("sv", "vhdl"):
        raise SystemExit(f"HDL={hdl}: use sv, vhdl or both")
    return [hdl]


def source(lab: Path, name: str) -> Path:
    """Find a source: a path that starts ../ as it is, else work/ or solution/, then rtl/."""
    if name.startswith("../"):
        return (lab / name).resolve()
    for folder in (which(), "rtl", "."):
        path = lab / folder / name
        if path.exists():
            return path
    raise FileNotFoundError(f"{name} is in neither {which()}/ nor rtl/ of {lab.name}")


def load(path: Path, name: str | None = None):
    """Import one Python file by path, so two labs can both have a golden.py."""
    path = Path(path).resolve()
    name = name or f"{path.parent.name}_{path.stem}"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def golden():
    """The module 2 golden model (the reference answer, which the vectors were made with)."""
    return load(GOLDEN / "solution" / "golden.py", "f8_golden")


def read_hex(path: Path, bits: int) -> list[int]:
    """Read one two's complement hex word per line; // starts a comment."""
    out = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        word = line.split("//")[0].strip()
        if word:
            v = int(word, 16)
            out.append(v - (1 << bits) if v >> (bits - 1) else v)
    return out


def run(
    lab: Path,
    hdl: str,
    top: str,
    sources: list[str],
    test_module: str,
    parameters: dict | None = None,
    tag: str = "",
    testcase: str | list[str] | None = None,
    extra_env: dict | None = None,
    check: bool = True,
) -> Path:
    """Build with Icarus (sv) or GHDL (vhdl), run the cocotb tests, return the results file."""
    from cocotb_tools.runner import get_runner

    build_dir = lab / "build" / which() / hdl / (tag or top)
    results = build_dir / "results.xml"
    results.unlink(missing_ok=True)
    ghdl = hdl == "vhdl"
    runner = get_runner("ghdl" if ghdl else "icarus")
    runner.build(
        sources=[source(lab, s) for s in sources],
        hdl_toplevel=top,
        build_dir=build_dir,
        build_args=["--std=08"] if ghdl else ["-g2012", "-Wall"],
        parameters={} if ghdl else (parameters or {}),
        timescale=None if ghdl else ("1ns", "1ps"),
        always=True,
        log_file=build_dir / "build.log",
    )
    kwargs = dict(
        hdl_toplevel=top,
        test_module=test_module,
        test_dir=lab / "tests",
        build_dir=build_dir,
        test_args=["--std=08", f"--workdir={build_dir}"] if ghdl else [],
        # numeric_std warns about every unknown value before the reset has flushed the pipeline.
        plusargs=["--ieee-asserts=disable"] if ghdl else [],
        parameters=(parameters or {}) if ghdl else {},
        testcase=testcase,
        results_xml=str(results),
        extra_env=extra_env or {},
    )
    try:
        runner.test(**kwargs)
    except (SystemExit, RuntimeError):
        if check:
            raise
    return results


def passed(results: Path) -> bool:
    """True only if the file exists, ran at least one test, and no test failed."""
    import xml.etree.ElementTree as ET

    if not results.exists():
        return False
    root = ET.parse(results).getroot()
    cases = list(root.iter("testcase"))
    bad = [c for c in cases if c.find("failure") is not None or c.find("error") is not None]
    return bool(cases) and not bad
