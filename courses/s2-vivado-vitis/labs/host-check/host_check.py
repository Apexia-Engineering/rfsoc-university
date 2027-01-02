# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Is this machine ready for Vivado and Vitis? Run it before you download anything.

    python3 host_check.py                         check this machine, installing to /tools/Xilinx
    python3 host_check.py --dest /data/Xilinx     install somewhere else
    python3 host_check.py --need-disk 120         the size the installer's summary page showed you
    python3 host_check.py --release 2026.2        check against another release

Each line ends in OK, CHECK or FAIL. FAIL means stop and fix it. CHECK means AMD does not
promise it, or it will hurt later. The script changes nothing and needs no packages.

The operating system lists come from UG973, "Supported Operating Systems", for each release.
"""
from __future__ import annotations

import argparse
import platform
import shutil
import subprocess
import sys
from pathlib import Path

# Minor versions AMD lists, by distribution ID from /etc/os-release. 24.04 with no point
# release is listed for 2026.1 but not for 2026.2, so it appears as "24.04" here.
SUPPORTED = {
    "2026.1": {
        "ubuntu": ["22.04.3", "22.04.4", "22.04.5", "24.04", "24.04.1", "24.04.2", "24.04.3"],
        "rhel": ["8.10", "9.4", "9.5", "9.6", "9.7", "10.0", "10.1"],
        "almalinux": ["8.10", "9.4", "9.5", "9.6", "9.7", "10.0", "10.1"],
        "rocky": ["8.10", "9.6", "9.7", "10.0", "10.1"],
    },
    "2026.2": {
        "ubuntu": ["22.04.4", "22.04.5", "24.04.1", "24.04.2", "24.04.3", "24.04.4", "26.04"],
        "rhel": ["8.10", "9.5", "9.6", "9.7", "9.8", "10.0", "10.1", "10.2"],
        "almalinux": ["8.10", "9.5", "9.6", "9.7", "9.8", "10.0", "10.1", "10.2"],
        "rocky": ["8.10", "9.6", "9.7", "9.8", "10.0", "10.1", "10.2"],
    },
}

# AMD's memory table gives the XCZU28DR, which has as much logic as the XCZU48DR, a typical
# 14 GB and a peak of 17 GB. The Vitis minimum is 32 GB (UG1742).
RAM_PEAK_GB = 17
RAM_VITIS_GB = 32
# UG1742: a full Vitis installation needs 200 GB. The installer's summary page has your number.
DISK_FULL_GB = 200

OK, CHECK, FAIL = "OK", "CHECK", "FAIL"
Result = "tuple[str, str, str]"  # what, verdict, why


def parse_os_release(text: str) -> dict[str, str]:
    """Turn /etc/os-release into a dictionary."""
    out = {}
    for line in text.splitlines():
        key, sep, value = line.partition("=")
        if sep:
            out[key.strip()] = value.strip().strip('"')
    return out


def point_release(osr: dict[str, str]) -> str:
    """The most exact version the file gives: Ubuntu keeps its point release in VERSION."""
    first = osr.get("VERSION", "").split(" ")[0]
    base = osr.get("VERSION_ID", "")
    return first if first.startswith(base) and first else base


def check_os(osr: dict[str, str], release: str) -> Result:
    name, version = osr.get("ID", "unknown"), point_release(osr)
    listed = SUPPORTED[release].get(name)
    what = f"{osr.get('NAME', name)} {version}"
    if listed is None:
        return what, CHECK, f"not one of the distributions this script knows; read UG973 for {release}"
    if version in listed:
        return what, OK, f"on AMD's list for {release}"
    major = ".".join(version.split(".")[: 2 if name == "ubuntu" else 1])
    if any(v == major or v.startswith(major + ".") for v in listed):
        return what, CHECK, f"AMD lists {', '.join(v for v in listed if v.startswith(major))} for {release}, not this one"
    return what, FAIL, f"AMD does not support it for {release}"


def check_arch(machine: str) -> Result:
    good = machine.lower() in ("x86_64", "amd64")
    return f"processor {machine}", OK if good else FAIL, "x86-64" if good else "the tools are x86-64 only"


def check_ram(gb: float) -> Result:
    what = f"{gb:.1f} GB of memory"
    if gb < RAM_PEAK_GB:
        return what, CHECK, f"a full RFSoC design can need {RAM_PEAK_GB} GB, so it will swap; small designs fit"
    if gb < RAM_VITIS_GB:
        return what, CHECK, f"enough for one Vivado build; below the {RAM_VITIS_GB} GB Vitis asks for"
    return what, OK, "enough for one build at a time"


def check_disk(free_gb: float, need_gb: float) -> Result:
    what = f"{free_gb:.0f} GB free"
    if free_gb < need_gb:
        return what, FAIL, f"less than the {need_gb:.0f} GB asked for"
    if free_gb < 1.25 * need_gb:
        return what, CHECK, f"it fits, with little room left for builds ({need_gb:.0f} GB asked for)"
    return what, OK, f"{need_gb:.0f} GB asked for"


def check_dest(path: str) -> Result:
    if " " in path:
        return f"install path {path!r}", FAIL, "AMD's installer does not accept spaces in the path"
    return f"install path {path}", OK, "no spaces"


def check_tinfo(ldconfig: str, is_ubuntu: bool) -> Result:
    """libtinfo.so.5 in the loader's cache. UG973 asks for it on Ubuntu."""
    if "libtinfo.so.5" in ldconfig:
        return "libtinfo.so.5", OK, "the loader can find it"
    return "libtinfo.so.5", FAIL if is_ubuntu else CHECK, "the loader cannot find it (module 2)"


def existing_parent(path: Path) -> Path:
    while not path.exists():
        path = path.parent
    return path


def this_machine(dest: str, release: str, need_disk: float) -> list[Result]:
    osr = parse_os_release(Path("/etc/os-release").read_text(encoding="utf-8"))
    mem_kb = int(Path("/proc/meminfo").read_text(encoding="utf-8").split("MemTotal:")[1].split()[0])
    free = shutil.disk_usage(existing_parent(Path(dest))).free
    try:
        cache = subprocess.run(["ldconfig", "-p"], capture_output=True, text=True, check=False).stdout
    except FileNotFoundError:
        cache = ""
    return [
        check_arch(platform.machine()),
        check_os(osr, release),
        check_ram(mem_kb * 1024 / 1e9),
        check_disk(free / 1e9, need_disk),
        check_dest(dest),
        check_tinfo(cache, osr.get("ID") == "ubuntu"),
    ]


def report(results: list[Result]) -> int:
    for what, verdict, why in results:
        print(f"{verdict:<5}  {what}: {why}")
    worst = [v for _, v, _ in results]
    print(f"{worst.count(FAIL)} to fix, {worst.count(CHECK)} to think about")
    return 1 if FAIL in worst else 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dest", default="/tools/Xilinx", help="where you will install (default /tools/Xilinx)")
    ap.add_argument("--release", default="2026.1", choices=sorted(SUPPORTED), help="tool release")
    ap.add_argument("--need-disk", type=float, default=DISK_FULL_GB, help=f"GB to allow (default {DISK_FULL_GB})")
    args = ap.parse_args()
    if sys.platform != "linux":
        print("This script reads Linux files. On Windows, compare your version with UG973 by hand.")
        return 1
    return report(this_machine(args.dest, args.release, args.need_disk))


if __name__ == "__main__":
    sys.exit(main())
