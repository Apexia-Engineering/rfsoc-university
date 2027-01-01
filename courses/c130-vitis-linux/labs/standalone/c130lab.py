# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Build and run a lab's C code on a computer, together with AMD's own driver sources.

The labs of 130 modules 2 to 6 use this from their tests. The same application files go into the
Vitis build for the board: only the headers in standalone/include are ours, and only here.
"""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

import get_drivers

HERE = Path(__file__).resolve().parent
DRIVERS = {  # which files of each AMD driver take part
    "gpio": ["xgpio", "xgpio_sinit"],
    "ttcps": ["xttcps", "xttcps_options", "xttcps_sinit"],
    "uartps": ["xuartps", "xuartps_hw", "xuartps_sinit"],
    "axidma": ["xaxidma", "xaxidma_bd", "xaxidma_bdring", "xaxidma_sinit"],
    "rfdc": ["xrfdc", "xrfdc_mixer", "xrfdc_clock", "xrfdc_ap", "xrfdc_dp", "xrfdc_mb", "xrfdc_sinit"],
}


def build(lab: Path, name: str, sources: list[str], drivers: tuple[str, ...] = (), flags: tuple[str, ...] = ()) -> Path:
    """Compile lab sources, the models and the named drivers into build/<name>. Returns the program."""
    top = get_drivers.folder()
    lib = top / "XilinxProcessorIPLib" / "drivers"
    common = top / "lib/bsp/standalone/src/common"
    out = lab / "build"
    out.mkdir(exist_ok=True)
    base = [os.environ.get("CC", "gcc"), "-std=gnu11", "-O1", "-g", "-D__arch64__", "-DSDT", "-D__BAREMETAL__",
            f"-I{lab / 'host'}", f"-I{HERE / 'include'}", f"-I{common}", *(f"-I{lib / d / 'src'}" for d in drivers), *flags]
    # AMD's files are compiled as they are, so their warnings are theirs. Ours have to be clean.
    theirs = [str(lib / d / "src" / f"{f}.c") for d in drivers for f in DRIVERS[d]] + [str(common / "xil_printf.c")]
    ours = [str(lab / s) for s in sources] + [str(HERE / "src" / f"{f}.c") for f in ("bus", "bsp", "metal")]
    objects = []
    for group, warn in ((theirs, ["-w"]), (ours, ["-Wall", "-Wextra", "-Werror"])):
        for src in group:
            obj = out / f"{name}-{Path(src).parent.name}-{Path(src).stem}.o"
            run = subprocess.run([*base, *warn, "-c", src, "-o", str(obj)], capture_output=True, text=True)
            if run.returncode:
                raise AssertionError(run.stderr)
            objects.append(str(obj))
    exe = out / name
    run = subprocess.run([base[0], *objects, "-lm", "-o", str(exe)], capture_output=True, text=True)
    if run.returncode:
        raise AssertionError(run.stderr)
    return exe


def run(exe: Path, *args: str) -> subprocess.CompletedProcess:
    """Run it. A program that hangs is a failed test, not a stuck one."""
    return subprocess.run([str(exe), *args], capture_output=True, text=True, timeout=20)
