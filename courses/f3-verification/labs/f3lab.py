# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Shared runner for the F3 labs: one cocotb test file, two languages, and planted bugs.

In this course the design is given and the test is yours, so the folders are:

    rtl/          the design. It is correct. Leave it alone.
    tests/        your test, which starts out too weak
    solution/     the reference: a file here replaces the one of the same name in tests/
    bugs.yaml     the block under test, and the bugs to plant in it

`build_and_run()` builds the design in SystemVerilog (Icarus) or VHDL (GHDL), with or without one
planted bug, and runs a cocotb test module on it. grade.py calls it once per bug. A planted bug is
one piece of text swapped for another, so you can always see exactly what was broken.
"""
from __future__ import annotations

import contextlib
import io
import logging
import os
import re
import shutil
import sys
from dataclasses import dataclass, field
from pathlib import Path
from xml.etree import ElementTree

import yaml

LABS = Path(__file__).resolve().parent
SYS_PATH = [p for p in sys.path if p != str(LABS)]
# A test that waits for something that never comes would run for ever. Give up after five minutes.
LIMIT_S = 300
if shutil.which("timeout") and "SIM_CMD_PREFIX" not in os.environ:
    os.environ["SIM_CMD_PREFIX"] = f"timeout -k 5 {LIMIT_S}"

EXT = {"sv": ".sv", "vhdl": ".vhd"}
HDL_ERROR = re.compile(r"^ERROR: .*:\d+:.*|^.*assertion error\):.*", re.M)
SIM = {"sv": "SystemVerilog on Icarus", "vhdl": "VHDL on GHDL"}


@dataclass
class Result:
    """What one simulation said."""

    passed: bool
    tests: int = 0
    failed: int = 0
    sim_ns: float = 0.0
    message: str = ""
    log: Path | None = None
    per_test: list[tuple[str, bool, float]] = field(default_factory=list)


def load_bugs(path: Path) -> dict:
    """Read bugs.yaml and check that every bug has a name and says what it is."""
    spec = yaml.safe_load(path.read_text(encoding="utf-8"))
    for bug in spec["bugs"]:
        for key in ("name", "says"):
            if not bug.get(key):
                raise SystemExit(f"{path.name}: a bug has no {key}")
    return spec


def plant(text: str, swap: dict, where: str) -> str:
    """Swap one piece of text for another. It must occur exactly once, or the bug is not the one meant."""
    n = text.count(swap["old"])
    if n != 1:
        raise SystemExit(f"{where}: the text to change occurs {n} times, not once:\n{swap['old']}")
    return text.replace(swap["old"], swap["new"])


def sources(lab: Path, spec: dict, hdl: str, build: Path, bug: dict | None) -> list[Path]:
    """Copy the design files into the build folder, with the bug planted if there is one."""
    out = []
    used = False
    for name in spec["sources"]:
        src = lab / "rtl" / (name + EXT[hdl])
        text = src.read_text(encoding="utf-8")
        if bug and bug.get("file", spec["sources"][-1]) == name:
            text = plant(text, bug[hdl], f"{bug['name']} ({hdl})")
            used = True
        dst = build / src.name
        dst.write_text(text, encoding="utf-8")
        out.append(dst)
    if bug and not used:
        raise SystemExit(f"{bug['name']}: its file is not one of the design's sources")
    return out


def build_and_run(
    lab: Path,
    spec: dict,
    hdl: str,
    tests: str,
    bug: dict | None = None,
    parameters: dict | None = None,
    seed: int | None = 1,
    testcase: str | None = None,
    waves: bool = False,
    env: dict | None = None,
) -> Result:
    """Build the block in `spec` and run spec['test'] from the folder `tests` on it."""
    from cocotb_tools.runner import get_runner

    # The simulator starts its own Python with this sys.path. It looks in the chosen folder first,
    # then in tests/, then in labs/ for the shared helpers.
    sys.path[:] = [str(lab / tests), str(lab / "tests"), str(LABS), *SYS_PATH]
    parameters = {**spec.get("parameters", {}), **(parameters or {})}
    build = lab / "build" / tests / spec["toplevel"] / hdl / (bug["name"] if bug else "good")
    shutil.rmtree(build, ignore_errors=True)
    build.mkdir(parents=True)
    vhdl = hdl == "vhdl"
    runner = get_runner("ghdl" if vhdl else "icarus")
    quiet = io.StringIO()
    log = build / "sim.log"
    logging.getLogger("cocotb_tools").setLevel(logging.CRITICAL)
    runner.log.setLevel(logging.CRITICAL)
    files = sources(lab, spec, hdl, build, bug)
    results = build / "results.xml"
    try:
        with contextlib.redirect_stdout(quiet):
            runner.build(
                sources=files,
                hdl_toplevel=spec["toplevel"],
                build_dir=build,
                build_args=["--std=08"] if vhdl else ["-g2012"],
                parameters={} if vhdl else parameters,
                timescale=None if vhdl else ("1ns", "1ps"),
                always=True,
                waves=waves,
                log_file=build / "build.log",
            )
    except (Exception, SystemExit):
        text = (build / "build.log").read_text(errors="replace").strip()
        return Result(False, message="does not compile: " + (text.splitlines() or ["see build.log"])[0], log=build / "build.log")
    try:
        with contextlib.redirect_stdout(quiet):
            runner.test(
                hdl_toplevel=spec["toplevel"],
                test_module=spec["test"],
                test_dir=lab / tests,
                build_dir=build,
                test_args=["--std=08", f"--workdir={build}"] if vhdl else [],
                parameters=parameters if vhdl else {},
                seed=seed,
                testcase=testcase,
                waves=waves,
                extra_env=env or {},
                results_xml=str(results),
                log_file=log,
            )
    except (Exception, SystemExit):
        pass  # a simulator that stopped with an error still leaves its log, and maybe results
    return read_results(results, log)


def read_results(results: Path, log: Path) -> Result:
    """Turn cocotb's results file into a Result. No file means the simulation never finished."""
    if not results.exists():
        tail = log.read_text(errors="replace").strip().splitlines() if log.exists() else []
        return Result(False, message=f"no results: it crashed, or was stopped after {LIMIT_S} s. Last line: " + (tail[-1] if tail else "none"), log=log)
    r = Result(True, log=log)
    for case in ElementTree.parse(results).getroot().iter("testcase"):
        if case.find("skipped") is not None:
            continue
        bad = case.find("failure")
        bad = bad if bad is not None else case.find("error")
        ns = next((float(p.get("value", 0)) for p in case.iter("property") if p.get("name") == "sim_time_duration"), 0.0)
        r.tests += 1
        r.sim_ns += ns
        r.per_test.append((case.get("name", "?"), bad is None, ns))
        if bad is not None:
            r.failed += 1
            if not r.message:
                text = (bad.get("message") or bad.get("error_msg") or bad.text or "failed").strip()
                r.message = f"{case.get('name')}: {text.splitlines()[0]}"
    r.passed = r.tests > 0 and r.failed == 0
    if r.tests == 0:
        r.message = "no tests ran"
    # cocotb never hears about an assertion that fails inside the simulator, so look for one (module 6).
    heard = HDL_ERROR.search(log.read_text(errors="replace")) if log.exists() else None
    if heard and r.passed:
        r.passed, r.message = False, "an assertion in the HDL failed: " + heard.group(0).strip()
    return r
