#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Check that this machine has the free toolchain the RFSoC University labs need.

    python3 tools/doctor.py        (or: make doctor)

Runs each tool, reads its version, and compares it with the minimum in
toolchains/versions.yaml. Exits 0 when every required tool is present and new
enough, 1 otherwise. Needs only the Python standard library, so it works before
you have made a virtual environment.

Run it with the Python you will use for the labs: activate your .venv first,
or cocotb and pytest show as missing.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERSIONS = ROOT / "toolchains" / "versions.yaml"
LESSON = "https://university.apexia-us.com/courses/s1-free-sim-tools"

# key, command, version pattern, level, where the fix is taught
#   required     the labs fail without it
#   recommended  you will want it, but the labs run without it (one viewer is enough)
#   optional     used by one module or by choice
CHECKS: list[tuple[str, list[str], str, str, str]] = [
    ("ghdl", ["ghdl", "--version"], r"GHDL (\d+\.\d+(?:\.\d+)?)", "required", "install-simulators"),
    ("iverilog", ["iverilog", "-V"], r"version (\d+\.\d+(?:\.\d+)?)", "required", "install-simulators"),
    ("verilator", ["verilator", "--version"], r"Verilator (\d+\.\d+(?:\.\d+)?)", "required", "install-simulators"),
    ("make", ["make", "--version"], r"Make (\d+\.\d+(?:\.\d+)?)", "required", "install-simulators"),
    # verilator --binary compiles the C++ it writes; any working c++ will do
    ("cxx", ["c++", "--version"], r"(\d+\.\d+(?:\.\d+)?)", "required", "install-simulators"),
    ("git", ["git", "--version"], r"version (\d+\.\d+(?:\.\d+)?)", "required", "git-for-hardware"),
    ("python", [sys.executable, "--version"], r"Python (\d+\.\d+\.\d+)", "required", "python-and-cocotb"),
    (
        "cocotb",
        [sys.executable, "-c", "import cocotb; print(cocotb.__version__)"],
        r"(\d+\.\d+\.\d+)",
        "required",
        "python-and-cocotb",
    ),
    ("pytest", [sys.executable, "-m", "pytest", "--version"], r"pytest (\d+\.\d+\.\d+)", "required", "python-and-cocotb"),
    # cocotb loads Python's shared library into the simulator (Ubuntu: libpython3-dev)
    (
        "libpython",
        [sys.executable, "-c", "import find_libpython, sys; p = find_libpython.find_libpython(); print(p) if p else sys.exit(1)"],
        r"(\d+\.\d+)",
        "required",
        "install-simulators",
    ),
    ("gtkwave", ["gtkwave", "--version"], r"v(\d+\.\d+\.\d+)", "recommended", "waveform-viewers"),
    ("surfer", ["surfer", "--version"], r"(\d+\.\d+\.\d+)", "recommended", "waveform-viewers"),
    ("vsg", ["vsg", "--version"], r"(\d+\.\d+\.\d+)", "optional", "editor-setup"),
    # VUnit comes with requirements.txt; only F2 module 16 uses it
    (
        "vunit",
        [sys.executable, "-c", "import vunit; print(vunit.__version__)"],
        r"(\d+\.\d+\.\d+)",
        "optional",
        "python-and-cocotb",
    ),
    ("docker", ["docker", "--version"], r"(\d+\.\d+\.\d+)", "optional", "container-and-codespaces"),
]

LABELS = {"cxx": "C++ compiler", "libpython": "libpython", "surfer": "Surfer", "docker": "Docker"}


def load_pins() -> dict[str, dict[str, str]]:
    """Read toolchains/versions.yaml with PyYAML if present, otherwise with a small
    reader that understands the file's two-level layout (no dependencies needed)."""
    text = VERSIONS.read_text(encoding="utf-8")
    try:
        import yaml  # type: ignore

        return {k: {kk: str(vv) for kk, vv in (v or {}).items() if not isinstance(vv, (dict, list))}
                for k, v in (yaml.safe_load(text).get("tools") or {}).items()}
    except ImportError:
        pass
    pins: dict[str, dict[str, str]] = {}
    current = None
    in_tools = False
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line.startswith("tools:"):
            in_tools = True
            continue
        if not line.startswith(" "):
            in_tools = False
            continue
        if not in_tools:
            continue
        m = re.match(r"^  ([a-z_0-9]+):\s*$", line)
        if m:
            current = m.group(1)
            pins[current] = {}
            continue
        m = re.match(r'^    ([a-z_]+):\s*"?([^"#>]*?)"?\s*$', line)
        if m and current:
            pins[current][m.group(1)] = m.group(2)
    return pins


def as_tuple(v: str) -> tuple[int, ...]:
    return tuple(int(x) for x in re.findall(r"\d+", v)[:3])


def probe(cmd: list[str], pattern: str) -> str | None:
    exe = cmd[0]
    if os.path.sep not in exe and not shutil.which(exe):
        return None
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if r.returncode != 0 and "import" in " ".join(cmd):
        return None
    m = re.search(pattern, r.stdout + r.stderr)
    return m.group(1) if m else ("unknown" if r.returncode == 0 else None)


def main() -> int:
    pins = load_pins()
    rows = []
    failed = []
    viewers_found = False
    for key, cmd, pattern, level, lesson in CHECKS:
        pin = pins.get(key, {})
        label = pin.get("label") or LABELS.get(key, key)
        need = pin.get("min") or pin.get("version") or ""
        found = probe(cmd, pattern)
        if found is None:
            status = "Missing" if level == "required" else f"Not found ({level})"
            if level == "required":
                failed.append((label, lesson))
        elif need and found != "unknown" and as_tuple(found) < as_tuple(need):
            status = "Too old"
            if level == "required":
                failed.append((label, lesson))
        else:
            status = "OK"
            if level == "recommended":
                viewers_found = True
        rows.append((label, found or "-", f"{need}+" if need else "any", status))

    w = [max(len(r[i]) for r in rows + [("Tool", "Found", "Needs", "Status")]) for i in range(4)]
    line = lambda r: "  ".join(c.ljust(w[i]) for i, c in enumerate(r))  # noqa: E731
    print(line(("Tool", "Found", "Needs", "Status")))
    print(line(tuple("-" * n for n in w)))
    for r in rows:
        print(line(r))
    print()
    if not viewers_found:
        print("Note: no waveform viewer found. The labs still run; S1 module 3 sets one up.")
    if not (os.environ.get("VIRTUAL_ENV") or sys.prefix != sys.base_prefix):
        print("Note: no virtual environment is active. Activate .venv before running the labs.")
    if failed:
        print(f"doctor: {len(failed)} required tool(s) missing or too old:")
        for label, lesson in failed:
            print(f"  {label}: see {LESSON}/{lesson}")
        return 1
    print("doctor: OK, every required tool is present.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
