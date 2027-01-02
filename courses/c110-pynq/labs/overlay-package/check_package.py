#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Check an overlay package before you share it.

    python3 check_package.py ../capture-overlay              the source tree
    python3 check_package.py dist/rfsocu_capture-0.1.0-py3-none-any.whl    what users will really get

The source tree can be perfect and the wheel empty, so check the wheel. Needs only Python 3.11.
"""
from __future__ import annotations

import configparser
import sys
import tomllib
import zipfile
from fnmatch import fnmatch
from pathlib import Path, PurePosixPath

GROUPS = ("pynq.overlays", "pynq.notebooks")


def from_tree(root: Path) -> tuple[list[str], dict[str, dict[str, str]], list[str]]:
    """(files that will be installed, entry points, dependencies), read from pyproject.toml."""
    meta = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    project, tools = meta["project"], meta["tool"]["setuptools"]
    files = []
    for package in tools["packages"]:
        folder = root / package.replace(".", "/")
        files += [p.relative_to(root).as_posix() for p in folder.glob("*.py")]
        for pattern in tools.get("package-data", {}).get(package, []):
            files += [p.relative_to(root).as_posix() for p in folder.glob(pattern)]
    return sorted(set(files)), project.get("entry-points", {}), project.get("dependencies", [])


def from_wheel(path: Path) -> tuple[list[str], dict[str, dict[str, str]], list[str]]:
    with zipfile.ZipFile(path) as z:
        files = [n for n in z.namelist() if ".dist-info/" not in n]
        ini = configparser.ConfigParser(delimiters=("=",))
        needs: list[str] = []
        for n in z.namelist():
            if n.endswith(".dist-info/entry_points.txt"):
                ini.read_string(z.read(n).decode())
            if n.endswith(".dist-info/METADATA"):
                needs = [ln.split(":", 1)[1].strip() for ln in z.read(n).decode().splitlines() if ln.startswith("Requires-Dist:")]
    return sorted(files), {s: dict(ini[s]) for s in ini.sections()}, needs


def problems(files: list[str], entries: dict[str, dict[str, str]], needs: list[str]) -> list[str]:
    bad = []
    have = set(files)
    bits = [f for f in files if f.endswith(".bit")]
    if not bits:
        bad.append("no .bit file is included: users will get `Bitstream file ... does not exist`")
    for b in bits:
        if str(PurePosixPath(b).with_suffix(".hwh")) not in have:
            bad.append(f"{b} has no .hwh of the same name beside it: PYNQ cannot build drivers for it")
    for h in (f for f in files if f.endswith(".hwh")):
        if str(PurePosixPath(h).with_suffix(".bit")) not in have:
            bad.append(f"{h} has no .bit of the same name beside it")
    if not entries.get("pynq.overlays"):
        bad.append("no pynq.overlays entry point: Overlay() will not look inside this package")
    for group in GROUPS:
        for name, module in entries.get(group, {}).items():
            folder = module.replace(".", "/")
            if f"{folder}/__init__.py" not in have:
                bad.append(f"{group} entry {name} points at {module}, which is not in the package")
            elif group == "pynq.overlays":
                for b in bits:
                    p = PurePosixPath(b)
                    if str(p) not in (f"{folder}/{p.stem}/{p.name}", f"{folder}/{p.name}"):
                        bad.append(f"{b} is not where PYNQ looks: {folder}/{p.stem}/{p.name}")
            elif not any(fnmatch(f, f"{folder}/*.ipynb") for f in files):
                bad.append(f"{group} entry {name} has no notebooks")
    for n in needs:
        if n.split()[0].lower().startswith("numpy") and any(c in n for c in "=>~"):
            bad.append(f"dependency `{n}` can make pip change NumPy, and PYNQ needs the one it came with")
    return bad


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__)
        return 2
    path = Path(argv[0])
    files, entries, needs = (from_wheel if path.suffix == ".whl" else from_tree)(path)
    bad = problems(files, entries, needs)
    for f in files:
        print("  ", f)
    for b in bad:
        print("PROBLEM:", b)
    print(f"{len(files)} files, {len(bad)} problem(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
