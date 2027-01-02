#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Say where this Python runs and whether PYNQ will work in it.

    python3 where.py

Run the same file in a JupyterLab terminal, over SSH, in your editor and on your laptop. Most
"PYNQ is broken" reports are really "this is not the Python I thought it was". In a notebook:

    import where; where.report()
"""
from __future__ import annotations

import os
import platform
import sys
from dataclasses import dataclass
from importlib import metadata
from pathlib import Path

FPGA_MANAGER = "/sys/class/fpga_manager/fpga0/firmware"  # the file PYNQ itself looks for
BOARD_VENV = "/usr/local/share/pynq-venv"


@dataclass
class Facts:
    on_board: bool
    root: bool
    python: tuple[int, int]
    prefix: str
    pynq: str | None
    numpy: str | None
    remote: str | None  # PYNQ_REMOTE_DEVICES
    machine: str = "?"


def version(package: str) -> str | None:
    try:
        return metadata.version(package)
    except metadata.PackageNotFoundError:
        return None


def gather() -> Facts:
    return Facts(
        on_board=Path(FPGA_MANAGER).exists(),
        root=hasattr(os, "geteuid") and os.geteuid() == 0,
        python=sys.version_info[:2],
        prefix=sys.prefix,
        pynq=version("pynq"),
        numpy=version("numpy"),
        remote=os.environ.get("PYNQ_REMOTE_DEVICES"),
        machine=platform.machine(),
    )


def findings(f: Facts) -> list[str]:
    """What will go wrong here, most important first. An empty list means PYNQ should work."""
    out = []
    if f.on_board:
        if f.pynq is None and f.prefix != BOARD_VENV:
            return [f"this is Ubuntu's Python, not PYNQ's ({BOARD_VENV}): start with sudo -i"]
        if not f.root:
            out.append("not root: loading a bitstream or opening /dev/mem will fail. Use sudo -i or JupyterLab")
        if f.remote:
            out.append(f"PYNQ_REMOTE_DEVICES={f.remote} on the board sends every call over the network: unset it")
    elif f.pynq is None:
        return ["no board and no pynq here: use the fake hardware in labs/fakehw, which needs neither"]
    elif not f.remote:
        out.append("pynq is here but PYNQ_REMOTE_DEVICES is not set: the import works, the first real call fails")
    if f.numpy and int(f.numpy.split(".")[0]) >= 2:
        out.append(f"NumPy {f.numpy}: pynq needs a version below 2.0")
    return out


def describe(f: Facts) -> str:
    if f.on_board:
        where = "the board"
    elif f.remote and f.pynq:
        where = f"a computer that drives the board at {f.remote} through PYNQ.remote"
    else:
        where = "a computer with no board attached"
    return (
        f"Python {f.python[0]}.{f.python[1]} on {where} ({f.machine}), "
        f"pynq {f.pynq or 'not installed'}, NumPy {f.numpy or 'not installed'}, root: {'yes' if f.root else 'no'}"
    )


def report() -> int:
    f = gather()
    print(describe(f))
    problems = findings(f)
    for p in problems:
        print("  -", p)
    if not problems:
        print("  PYNQ should work here")
    return len(problems)


if __name__ == "__main__":
    report()
