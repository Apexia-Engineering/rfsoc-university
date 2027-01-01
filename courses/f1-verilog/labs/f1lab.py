# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Shared helpers for the F1 Verilog and SystemVerilog labs.

Each lab keeps the files you edit in rtl/ and, when the lab is an exercise, the
reference answer in solution/. The tests are the same either way:

    make test        your design: the files in rtl/
    make solution    the reference: solution/ first, then rtl/ for given files
    make check       what CI runs: the solution must pass and the starter must fail

F1_SRC (rtl or solution) chooses the folder. A source missing from solution/ is
taken from rtl/, so files the lab gives you live only in rtl/. A source named
"../other-lab/solution/file.sv" is taken from that lab as it is.

For tests:
    run(...)         build with Icarus Verilog and run cocotb tests
    sim(...)         run a SystemVerilog testbench on Icarus and on Verilator
    start(dut)       start the clock and hold reset for two cycles
    tick(dut, a=1)   drive inputs, then let one rising edge pass
    settle(dut, a=1) drive inputs of combinational logic and let them settle
    uint(h), sint(h) read a signal as a number, with a clear message if it is X or Z
    cost(...)        LUTs, flip-flops and latches from Yosys, or None if Yosys is absent

From the command line (what the Makefile calls):
    python -m f1lab compile|lint|cost module [module ...]
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


# ------------------------------------------------------------------ files
def source(lab: Path, name: str) -> Path:
    if name.startswith("../"):  # a file from another lab, used as it is
        return (lab / name).resolve()
    which = os.environ.get("F1_SRC", "rtl")
    for folder in (which, "rtl"):
        path = lab / folder / name
        if path.exists():
            return path
    raise FileNotFoundError(f"{name} is in neither {which}/ nor rtl/")


def needs(lab: Path, top: str) -> list[Path]:
    """The file of module `top`, then the file of every module of this lab that it uses."""
    known = {p.stem for d in (os.environ.get("F1_SRC", "rtl"), "rtl") for p in (lab / d).glob("*.sv")}
    todo, found = [top], {}
    while todo:
        name = todo.pop(0)
        found[name] = source(lab, f"{name}.sv")
        words = set(re.findall(r"\w+", found[name].read_text(encoding="utf-8")))
        todo += sorted(w for w in words & known if w not in found and w not in todo)
    return list(found.values())


def rel(path: Path) -> str:
    """A path the way you would type it from the lab folder."""
    try:
        return str(path.relative_to(Path.cwd()))
    except ValueError:
        return str(path)


# ------------------------------------------------------------------ simulation
def run(
    lab: Path,
    sources: list[str],
    toplevel: str,
    test_module: str,
    parameters: dict | None = None,
    tag: str = "",
    testcase: str | list[str] | None = None,
) -> None:
    """Build `sources` with Icarus Verilog (SystemVerilog 2012) and run the cocotb tests in
    `test_module`. `testcase` limits the run to the named tests. F1_WAVES=1 keeps an FST waveform."""
    __tracebackhide__ = True  # pytest then shows the lab's test, not this helper
    from cocotb_tools.runner import get_runner

    which = os.environ.get("F1_SRC", "rtl")
    waves = os.environ.get("F1_WAVES", "0") == "1"
    build_dir = lab / "build" / which / (tag or toplevel)
    runner = get_runner("icarus")
    runner.build(
        sources=[source(lab, s) for s in sources],
        hdl_toplevel=toplevel,
        build_dir=build_dir,
        build_args=["-g2012"],
        parameters=parameters or {},
        timescale=("1ns", "1ps"),
        waves=waves,
        always=True,
    )
    runner.test(
        hdl_toplevel=toplevel,
        test_module=test_module,
        test_dir=lab / "tests",
        build_dir=build_dir,
        testcase=testcase,
        waves=waves,
        results_xml=str(build_dir / "results.xml"),
    )


def sim(lab: Path, sources: list[str], toplevel: str, tools: tuple[str, ...] = ("icarus", "verilator")) -> dict[str, str]:
    """Compile a self-checking SystemVerilog testbench and run it on each tool.

    Returns what each printed. A testbench passes when it prints PASS, never prints FAIL
    and exits cleanly; anything else raises AssertionError with the output.
    """
    __tracebackhide__ = True
    which = os.environ.get("F1_SRC", "rtl")
    files = [str(source(lab, s)) for s in sources]
    printed = {}
    for tool in tools:
        out = lab / "build" / which / f"{toplevel}-{tool}"
        out.mkdir(parents=True, exist_ok=True)
        if tool == "icarus":
            build = ["iverilog", "-g2012", "-o", str(out / "sim.vvp"), "-s", toplevel, *files]
            go = ["vvp", "-n", str(out / "sim.vvp")]
        else:
            build = ["verilator", "--binary", "-j", "2", "-Wno-fatal", "-CFLAGS", "-O0", "--timescale", "1ns/1ps",
                     "--top-module", toplevel, "--Mdir", str(out), "-o", "sim", *files]
            go = [str(out / "sim")]
        made = subprocess.run(build, cwd=lab, capture_output=True, text=True)
        assert made.returncode == 0, f"{tool} did not build {toplevel}:\n{made.stdout}{made.stderr}"
        ran = subprocess.run(go, cwd=lab, capture_output=True, text=True, timeout=120)
        text = ran.stdout + ran.stderr
        ok = ran.returncode == 0 and re.search(r"\bPASS\b", text) and not re.search(r"\bFAIL\b", text)
        assert ok, f"{toplevel} on {tool}:\n{text}"
        printed[tool] = text
    return printed


# ------------------------------------------------------------------ cocotb helpers
def _bits(handle) -> tuple[int, int]:
    value = handle.value
    text = str(value)
    assert set(text) <= {"0", "1"}, (
        f"{handle._name} is {text}: X means no value was ever given to it, or an X fed it; Z means nothing drives it"
    )
    return int(text, 2), len(text)


def uint(handle) -> int:
    """The signal as an unsigned number."""
    return _bits(handle)[0]


def sint(handle) -> int:
    """The signal as a two's complement number."""
    value, width = _bits(handle)
    return value - (1 << width) if value >> (width - 1) else value


def drive(dut, **inputs: int) -> None:
    """Put a number on each named input. Negative numbers become two's complement."""
    for name, value in inputs.items():
        handle = getattr(dut, name)
        handle.value = value & ((1 << len(handle)) - 1)


async def settle(dut, **inputs: int) -> None:
    """Drive inputs of combinational logic, then wait 1 ns so outputs can be read."""
    from cocotb.triggers import Timer

    drive(dut, **inputs)
    await Timer(1, unit="ns")


async def start(dut, cycles: int = 2, period_ns: int = 10, **inputs: int) -> None:
    """Start dut.clk, drive `inputs`, and hold dut.rst high for `cycles` rising edges.

    Returns with reset low and the clock low, ready for tick().
    """
    import cocotb
    from cocotb.clock import Clock
    from cocotb.triggers import FallingEdge

    cocotb.start_soon(Clock(dut.clk, period_ns, unit="ns").start())
    drive(dut, rst=1, **inputs)
    for _ in range(cycles):
        await FallingEdge(dut.clk)
    drive(dut, rst=0)


async def tick(dut, **inputs: int) -> None:
    """One clock cycle. Inputs change now, while the clock is low; the next rising edge samples
    them; the call returns at the falling edge after it, when every register has settled."""
    from cocotb.triggers import FallingEdge

    drive(dut, **inputs)
    await FallingEdge(dut.clk)


# ------------------------------------------------------------------ lint and cost
def lint(files: list[Path], top: str, flags: list[str] | None = None) -> str:
    """Verilator's opinion of one module. An empty string means it found nothing to say."""
    folders = dict.fromkeys([os.environ.get("F1_SRC", "rtl"), "rtl"])  # where instances are looked up
    dirs = [a for d in folders if Path(d).is_dir() for a in ("-y", d)]
    cmd = ["verilator", "--lint-only", "-Wall", "--timing", "--top-module", top, *(flags or []), *dirs, *[str(f) for f in files]]
    r = subprocess.run(cmd, capture_output=True, text=True)
    return (r.stdout + r.stderr).strip()


LUTS = re.compile(r"^LUT[1-6]$")
FLOPS = re.compile(r"^FD[RSCP]E$")
LATCHES = re.compile(r"^LD[CP]E$")


def _yosys(script: str, what: str) -> dict | None:
    """Run a script that leaves a `stat -json` report in STAT, and return the report."""
    tool = shutil.which("yowasp-yosys") or shutil.which("yosys")
    beside = Path(sys.executable).with_name("yowasp-yosys")
    if not tool and beside.exists():
        tool = str(beside)
    if not tool:
        return None
    Path("build").mkdir(exist_ok=True)  # Yosys from PyPI runs in a sandbox that sees only the current folder
    with tempfile.TemporaryDirectory(dir="build", prefix="yosys-") as tmp:
        report = Path(os.path.relpath(tmp)) / "stat.json"
        r = subprocess.run([tool, "-q", "-p", script.replace("STAT", report.as_posix())], capture_output=True, text=True)
        if r.returncode != 0:
            said = [line for line in (r.stdout + r.stderr).splitlines() if line.strip() and "Warning" not in line]
            raise RuntimeError(f"Yosys could not synthesize {what}: " + " ".join(said[-2:]))
        return json.loads(report.read_text(encoding="utf-8"))


def cost(files: list[Path], top: str, parameters: dict | None = None) -> dict[str, int] | None:
    """Synthesize `top`, with everything inside it, for UltraScale+ and count what it became.

    Keys: luts, ffs, latches, carry (blocks of 4 bits), srl, lutram, bram, uram, dsp, muxf.
    Returns None when Yosys is not installed (pip install yowasp-yosys). Yosys is not Vivado:
    expect the same flip-flops and the same kind of hardware, and a LUT count that differs a little.
    """
    sets = " ".join(f"-set {k} {v}" for k, v in (parameters or {}).items())
    script = f"read_verilog -sv {' '.join(os.path.relpath(f) for f in files)}; "
    script += f"chparam {sets} {top}; " if sets else ""
    script += f"synth_xilinx -family xcup -flatten -noiopad -top {top}; tee -q -o STAT stat -json"
    report = _yosys(script, top)
    return _tally(report["design"]) if report else None


def costs(files: list[Path], tops: list[str]) -> dict[str, dict[str, int]] | None:
    """cost() for several modules in one Yosys run, much quicker than one run each.
    Only for modules with no instances inside them, and with their parameters at the defaults."""
    script = f"read_verilog -sv {' '.join(os.path.relpath(f) for f in files)}; "
    script += "read_verilog -lib -specify -DTIMING=1 +/xilinx/cells_sim.v; read_verilog -lib +/xilinx/cells_xtra.v; "
    script += "hierarchy -check; synth_xilinx -family xcup -noiopad -run prepare:; tee -q -o STAT stat -json"
    report = _yosys(script, " ".join(tops))
    return {t: _tally(report["modules"]["\\" + t]) for t in tops} if report else None


def _tally(stat: dict) -> dict[str, int]:
    cells = stat.get("num_cells_by_type", {})

    def count(match) -> int:
        return sum(n for name, n in cells.items() if match(name))

    return {
        "luts": count(LUTS.match) + cells.get("INV", 0),  # an inverter takes a LUT unless one absorbs it
        "ffs": count(FLOPS.match),
        "latches": count(LATCHES.match),
        "carry": cells.get("CARRY4", 0) + 2 * cells.get("CARRY8", 0),
        "srl": count(lambda n: n.startswith("SRL")),
        "lutram": count(lambda n: n.startswith("RAM") and not n.startswith("RAMB")),
        "bram": count(lambda n: n.startswith("RAMB")),
        "uram": count(lambda n: n.startswith("URAM")),
        "dsp": count(lambda n: n.startswith("DSP48")),
        "muxf": count(lambda n: n.startswith("MUXF")),
    }


NAMES = {
    "luts": ("LUT", "LUTs"), "ffs": ("flip-flop", "flip-flops"), "latches": ("LATCH", "LATCHES"),
    "carry": ("carry block", "carry blocks"), "srl": ("SRL", "SRLs"), "lutram": ("LUT RAM", "LUT RAMs"),
    "bram": ("block RAM", "block RAMs"), "uram": ("UltraRAM", "UltraRAMs"), "dsp": ("DSP slice", "DSP slices"),
    "muxf": ("wide mux", "wide muxes"),
}


def describe(c: dict[str, int]) -> str:
    """LUTs and flip-flops always, the rest only when there are some."""
    return ", ".join(f"{n} {NAMES[k][n != 1]}" for k, n in c.items() if n or k in ("luts", "ffs"))


# ------------------------------------------------------------------ command line
def main() -> int:
    ap = argparse.ArgumentParser(prog="f1lab", description="compile, lint or cost the modules of a lab")
    ap.add_argument("action", choices=["compile", "lint", "cost"])
    ap.add_argument("tops", nargs="+", help="module names; each lives in <name>.sv")
    ap.add_argument("--pkgs", default="", help="package files, read first")
    ap.add_argument("--flags", default="", help="extra Verilator flags for lint")
    args = ap.parse_args()
    lab = Path.cwd()
    pkgs = [source(lab, p) for p in args.pkgs.split()]
    mods = {t: source(lab, f"{t}.sv") for t in args.tops}
    every = [*pkgs, *mods.values()]
    bad = 0

    if args.action == "compile":
        cmd = ["iverilog", "-g2012", "-Wall", "-Wno-timescale", "-o", os.devnull, *[rel(f) for f in every]]
        r = subprocess.run(cmd, capture_output=True, text=True)
        said = [line for line in (r.stdout + r.stderr).splitlines() if "sorry:" not in line]
        for line in said:
            print(line)
        if r.returncode != 0:
            print("compile: failed. Fix the first error and try again: it may have caused the others")
        elif said:
            print("compile: it builds, with the warnings above")
        else:
            print(f"compile: clean ({', '.join(rel(f) for f in every)})")
        return r.returncode

    for top, path in mods.items():
        if args.action == "lint":
            said = lint([Path(rel(f)) for f in [*pkgs, path]], top, args.flags.split())
            print(f"lint: {rel(path)}: " + (f"\n{said}" if said else "clean"))
            bad += bool(said)
        else:
            try:
                c = cost(list(dict.fromkeys([*pkgs, *needs(lab, top)])), top)
            except RuntimeError as e:
                print(f"cost: {e}")
                bad += 1
                continue
            if c is None:
                print("cost: Yosys is not installed. In the course's virtual environment: pip install yowasp-yosys")
                return 1
            print(f"cost: {top}: {describe(c)}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
