# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Run a build.tcl against the pretend Vivado in mock_vivado.tcl and hand back what happened.

A build script is a program, so it gets tests like one. This needs Tcl but not Vivado: the tclsh
program if it is installed, otherwise the Tcl library that other tools often bring along.

    python3 dryrun.py ../gpio-blinky-vivado/build.tcl     from an empty folder
"""
from __future__ import annotations

import ctypes
import ctypes.util
import json
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve().parent
LIBRARY = ctypes.util.find_library("tcl8.6")
TCLSH = shutil.which("tclsh") or shutil.which("tclsh8.6")
AVAILABLE = bool(TCLSH or LIBRARY)


@dataclass
class Result:
    code: int
    out: str
    ports: dict[str, tuple[str, int]] = field(default_factory=dict)  # of the block design's wrapper
    addresses: dict[str, tuple[int, int]] = field(default_factory=dict)  # slave: (base, size)
    numbers: dict = field(default_factory=dict)


def run(script: Path, cwd: Path, **env: str) -> Result:
    here = {**os.environ, **{k: str(v) for k, v in env.items()}}
    cmd = [TCLSH, str(HERE / "mock_vivado.tcl"), str(script)] if TCLSH else [sys.executable, __file__, str(script)]
    r = subprocess.run(cmd, cwd=cwd, env=here, capture_output=True, text=True, check=False)
    res = Result(r.returncode, r.stdout + r.stderr)
    wrapper, numbers = cwd / "mock_wrapper.txt", cwd / "numbers.json"
    if wrapper.exists():
        for line in wrapper.read_text().splitlines():
            w = line.split()
            if w[0] == "address":
                res.addresses[w[1].split("/")[0]] = (int(w[2], 0), int(w[3]))
            else:
                res.ports[w[0]] = (w[1], int(w[2]))
    if numbers.exists():
        res.numbers = json.loads(numbers.read_text())
    return res


def with_library(script: str) -> int:
    """tclsh in ten lines, for machines that have libtcl but no tclsh."""
    tcl = ctypes.CDLL(LIBRARY)
    tcl.Tcl_CreateInterp.restype = ctypes.c_void_p
    tcl.Tcl_GetVar.restype = tcl.Tcl_GetStringResult.restype = ctypes.c_char_p
    tcl.Tcl_GetVar.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int]
    tcl.Tcl_GetStringResult.argtypes = [ctypes.c_void_p]
    tcl.Tcl_Eval.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
    tcl.Tcl_FindExecutable(sys.executable.encode())
    interp = tcl.Tcl_CreateInterp()
    code = tcl.Tcl_Eval(interp, f"set argv [list {{{script}}}]; source {{{HERE / 'mock_vivado.tcl'}}}".encode())
    tcl.Tcl_Eval(interp, b"flush stdout")
    if code:
        print(tcl.Tcl_GetVar(interp, b"errorInfo", 1).decode(), file=sys.stderr)
    return 1 if code else 0


if __name__ == "__main__":
    sys.exit(with_library(sys.argv[1]) if not TCLSH else subprocess.call([TCLSH, str(HERE / "mock_vivado.tcl"), sys.argv[1]]))
