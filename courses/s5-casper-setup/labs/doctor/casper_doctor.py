#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Check a CASPER toolflow setup for an RFSoC board in seconds, before a build finds the fault in an hour.

    python3 casper_doctor.py ~/casper/mlib_devel/startsg.local
    python3 casper_doctor.py startsg.local --mlib ~/casper/mlib_devel

It reads startsg.local with bash, as startsg does, and then looks at every path, version and tool
the build will use. Each finding says when you would have met it without this script:

    start     startsg stops, or MATLAB does not open
    early     a build stops in its first minutes, before Vivado starts
    the end   the build fails after Vivado has finished

Exit code 1 if anything fails. Python 3.8 or newer, standard library only. It changes nothing.
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

# Which versions belong together. From the CASPER compatibility matrix and each branch's
# startsg.local.example; m2025a is not in the published matrix yet.
BRANCHES = {
    "m2021a": {"matlab": "R2021a", "vivado": ("2021.1", "2021.2"), "python": ("3.8",), "ubuntu": ("20.04",)},
    "m2022a": {"matlab": "R2022a", "vivado": ("2023.1",), "python": ("3.8",), "ubuntu": ("20.04",)},
    "m2025a": {"matlab": "R2025a", "vivado": ("2025.1",), "python": (), "ubuntu": ("22.04", "24.04")},
}
NAMES = ("MATLAB_PATH", "XILINX_PATH", "COMPOSER_PATH", "PLATFORM", "JASPER_BACKEND", "XLNX_DT_REPO_PATH",
         "CASPER_PYTHON_VENV_ON_START", "MLIB_DEVEL_PATH", "LD_PRELOAD", "XILINXD_LICENSE_FILE", "XILINXD_LICENCE_FILE")
MODULES = ("numpy", "yaml", "colorlog", "odict", "six", "lxml", "xml2vhdl")       # what the Python half imports


def read_config(path: Path) -> dict[str, tuple[str, bool]]:
    """Every variable the file sets: name to (value, is it exported). Bash does the reading."""
    script = 'source "$1" >/dev/null 2>&1; shift; for n in "$@"; do d=$(declare -p "$n" 2>/dev/null) || continue; ' \
             'f=${d#declare -}; f=${f%% *}; printf "%s\\0%s\\0%s\\0" "$n" "${!n}" "$f"; done'
    env = {k: v for k, v in os.environ.items() if k in ("HOME", "PATH", "USER", "LANG")}
    out = subprocess.run(["bash", "-c", script, "bash", str(path), *NAMES], env=env, stdout=subprocess.PIPE, check=True).stdout
    parts = out.decode().split("\0")[:-1]
    return {n: (v, "x" in flags) for n, v, flags in zip(parts[::3], parts[1::3], parts[2::3])}


def version_in(path: str) -> str:
    """The AMD release a path belongs to: .../Vivado/2023.1 or .../2025.1/Vivado."""
    found = re.findall(r"(?<![\d.])(20\d\d\.\d)(?![\d])", path)
    return found[-1] if found else ""


def matlab_release(root: Path) -> tuple[str, str]:
    """('R2022a', 'Update 6') from MATLAB's own VersionInfo.xml, or from the folder name."""
    info = root / "VersionInfo.xml"
    text = info.read_text(errors="replace") if info.exists() else ""
    rel, upd = re.search(r"<release>\s*(R\d{4}[ab])", text), re.search(r"Update\s+\d+", text)
    if rel:
        return rel.group(1), upd.group(0) if upd else "no update"
    name = re.search(r"R20\d\d[ab]", str(root))
    return (name.group(0) if name else ""), ""


def git_branch(repo: Path) -> str:
    """The checked-out branch, or the tag if HEAD is detached, or ''."""
    def git(*args):
        r = subprocess.run(["git", "-C", str(repo), *args], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        return r.stdout.decode().strip() if r.returncode == 0 else ""
    name = git("symbolic-ref", "--short", "HEAD")
    return name or git("describe", "--tags", "--exact-match") or ("a detached commit" if git("rev-parse", "HEAD") else "")


def tools_after(settings: Path) -> dict[str, str]:
    """Where bash finds each program once AMD's settings script has run, as it has inside startsg."""
    script = 'source "$1" >/dev/null 2>&1; for t in vivado xsct dtc; do echo "$t $(command -v $t)"; done'
    out = subprocess.run(["bash", "-c", script, "bash", str(settings)], stdout=subprocess.PIPE).stdout.decode()
    return {t: where for t, _, where in (line.partition(" ") for line in out.splitlines()) if where}


class Findings(list):
    def ok(self, what, seen):
        self.append(("ok", "", what, seen))

    def warn(self, what, seen):
        self.append(("warn", "", what, seen))

    def fail(self, when, what, seen):
        self.append(("FAIL", when, what, seen))

    def test(self, good, when, what, seen, fix=""):
        self.ok(what, seen) if good else self.fail(when, what, f"{seen}. {fix}".rstrip(". ") + ".")
        return good


def examine(config: Path, mlib: Path | None = None, os_release: Path = Path("/etc/os-release")) -> Findings:
    out, cfg = Findings(), read_config(config)
    val = lambda n: cfg.get(n, ("", False))[0]                     # noqa: E731
    mlib = mlib or Path(val("MLIB_DEVEL_PATH") or config.resolve().parent)

    # ---- the library, which decides what everything else must be ----
    if not out.test((mlib / "startsg").exists(), "start", "mlib_devel", f"{mlib}" if (mlib / "startsg").exists() else f"no startsg in {mlib}",
                    "Give its folder with --mlib"):
        return out
    branch = git_branch(mlib)
    base = next((b for b in BRANCHES if branch == b or branch.startswith(b + "-")), "")
    want = BRANCHES.get(base)
    if want:
        out.ok("branch", branch)
    else:
        out.warn("branch", f"{branch or 'not a git clone'}: not one this script knows, so versions are not compared")
    out.test(os.access(mlib / "casper_library", os.W_OK), "start", "writable", "casper_library" if os.access(mlib / "casper_library", os.W_OK)
             else "casper_library is not writable by you", "startsg refuses to start. Clone it as your own user")
    if " " in str(mlib):
        out.fail("early", "spaces", f"the path {mlib} has a space in it. The tools split it there.")

    # ---- the three big installs ----
    roots = {}
    for name, needed in (("MATLAB_PATH", "bin/matlab"), ("XILINX_PATH", "bin/vivado"), ("COMPOSER_PATH", "settings64.sh")):
        path = Path(val(name))
        if not val(name):
            out.fail("start", name, "not set.")
        elif not path.is_dir():
            out.fail("start", name, f"{path} is not a folder.")
        elif not (path / needed).exists():
            out.fail("start", name, f"{path} has no {needed}. Is it one level too high or too low?")
        else:
            roots[name] = path
            out.ok(name, str(path))
    if want and "MATLAB_PATH" in roots:
        rel, update = matlab_release(roots["MATLAB_PATH"])
        out.test(rel == want["matlab"], "start", "MATLAB", f"{rel or 'release unknown'} {update}".strip(), f"Branch {branch} needs {want['matlab']}")
        if rel == "R2022a" and update and (update == "no update" or int(update.split()[1]) < 6):
            out.warn("MATLAB", f"AMD lists R2022a Update 6 for this Model Composer. This is {update}")
    versions = {n: version_in(str(roots[n])) for n in ("XILINX_PATH", "COMPOSER_PATH") if n in roots}
    if want and versions.get("XILINX_PATH"):
        out.test(versions["XILINX_PATH"] in want["vivado"], "start", "Vivado", versions["XILINX_PATH"],
                 f"Branch {branch} needs {' or '.join(want['vivado'])}")
    if len(versions) == 2 and all(versions.values()):
        out.test(len(set(versions.values())) == 1, "start", "same release", " and ".join(sorted(set(versions.values()))),
                 "Vivado and Model Composer must match")

    # ---- what only an RFSoC build needs: the device tree, made after Vivado is done ----
    backend = val("JASPER_BACKEND") or "vivado"
    out.test(backend == "vitis", "the end", "JASPER_BACKEND", backend,
             "With vivado you get an .fpg and no .dtbo, and a design with converters needs both. Set it to vitis")
    dt, exported = cfg.get("XLNX_DT_REPO_PATH", ("", False))
    if not dt:
        out.fail("the end", "device tree", "XLNX_DT_REPO_PATH is not set. The build stops after the .fpg is written.")
    elif not exported:
        out.fail("the end", "device tree", "XLNX_DT_REPO_PATH is set without export, and startsg does not export it for you.")
    elif not Path(dt).is_dir():
        out.fail("the end", "device tree", f"{dt} is not a folder.")
    else:
        dt_branch, release = git_branch(Path(dt)), versions.get("XILINX_PATH", "")
        out.test(bool(release) and release in dt_branch, "the end", "device tree", f"{dt_branch or 'not a git clone'}",
                 f"Check out xlnx_rel_v{release}, the release your Vivado belongs to" if release else "Fix XILINX_PATH first, then check out the matching xlnx_rel branch")
    if "COMPOSER_PATH" in roots:
        path = tools_after(roots["COMPOSER_PATH"] / "settings64.sh")
        for tool, when, fix in (("vivado", "early", "Install Vivado next to Model Composer, from the same installer"),
                                ("xsct", "the end", "It comes with Vitis, and writes the .dtbo. Choose Vitis in the installer, not only Vivado"),
                                ("dtc", "the end", "sudo apt install device-tree-compiler")):
            out.test(tool in path, when, tool, path.get(tool, "not found after startsg sets up the tools"), fix)

    # ---- Python ----
    venv = val("CASPER_PYTHON_VENV_ON_START")
    python = Path(venv) / "bin" / "python"
    if not venv:
        out.warn("Python", "CASPER_PYTHON_VENV_ON_START is not set: activate your environment before every startsg")
    elif not python.exists():
        out.fail("early", "Python", f"no environment at {venv}. startsg carries on without one, and uses the system's Python.")
    else:
        code = "import importlib.util as u, sys\nprint('%d.%d' % sys.version_info[:2], *[m for m in sys.argv[1:] if u.find_spec(m) is None])\n" \
               "try:\n from importlib.metadata import version\n print(version('casperfpga'))\nexcept Exception: print('none')"
        said = subprocess.run([str(python), "-c", code, *MODULES], stdout=subprocess.PIPE).stdout.decode().splitlines()
        ver, *missing = said[0].split()
        if want and want["python"]:
            out.test(ver in want["python"], "early", "Python", ver, f"CASPER tests {' and '.join(want['python'])}")
        else:
            out.ok("Python", ver)
        out.test(not missing, "early", "packages", "all found" if not missing else f"missing {', '.join(missing)}",
                 "pip install -r requirements.txt in mlib_devel, with the environment active")
        if said[1] == "none":
            out.warn("casperfpga", "not in this environment. You need it to talk to a board, not to build")
        else:
            out.test(not said[1].startswith("0.1."), "early", "casperfpga", said[1], "That is the 2019 release from PyPI. Install the py38 branch from GitHub")

    # ---- the rest ----
    if val("XILINXD_LICENCE_FILE"):
        out.fail("start", "license", "XILINXD_LICENCE_FILE is spelled with a C. AMD's tools read XILINXD_LICENSE_FILE.")
    if os_release.exists() and want:
        text = os_release.read_text()
        name, num = (re.search(rf'^{k}="?([^"\n]*)', text, re.M) for k in ("ID", "VERSION_ID"))
        here = f"{name.group(1) if name else '?'} {num.group(1) if num else '?'}"
        out.ok("system", here) if here in {f"ubuntu {u}" for u in want["ubuntu"]} else out.warn(
            "system", f"{here}. CASPER tests this branch on Ubuntu {' or '.join(want['ubuntu'])}")
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("config", type=Path, help="your startsg.local")
    ap.add_argument("--mlib", type=Path, help="the mlib_devel clone, if startsg.local is somewhere else")
    args = ap.parse_args()
    if not args.config.is_file():
        print(f"no such file: {args.config}")
        return 2
    found = examine(args.config, args.mlib)
    for status, when, what, seen in found:
        print(f"{status:<5} {what:<15} {seen}" + (f"  [you would meet this: {when}]" if when else ""))
    bad = sum(f[0] == "FAIL" for f in found)
    print(f"\n{bad} problem(s), {sum(f[0] == 'warn' for f in found)} warning(s)" if bad else "\nready to build")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
