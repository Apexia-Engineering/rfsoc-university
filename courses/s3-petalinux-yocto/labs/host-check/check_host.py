#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Check whether a Linux machine is ready to build embedded Linux for the RFSoC.

    python3 check_host.py                                  PetaLinux, this folder's disk
    python3 check_host.py --flow yocto-wrynose --dir /build

It reads and reports. It installs nothing, needs no root and changes nothing.
Exit code: 0 if nothing says STOP, 1 otherwise.

Where the numbers come from:
  petalinux         AMD UG1144, "Installation Requirements"
  yocto-scarthgap   Yocto Project Reference Manual 5.0, "System Requirements"
  yocto-wrynose     Yocto Project Reference Manual 6.0, "System Requirements"
"""
from __future__ import annotations

import argparse
import dataclasses
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

GIB = 1024**3


@dataclasses.dataclass
class Flow:
    disk_gb: int
    ram_gb: int
    cores: int
    python: tuple[int, int]
    gcc: int
    needs_bash_sh: bool


FLOWS = {
    "petalinux": Flow(disk_gb=100, ram_gb=8, cores=8, python=(3, 8), gcc=8, needs_bash_sh=True),
    "yocto-scarthgap": Flow(disk_gb=90, ram_gb=8, cores=4, python=(3, 8), gcc=8, needs_bash_sh=False),
    "yocto-wrynose": Flow(disk_gb=140, ram_gb=32, cores=4, python=(3, 9), gcc=10, needs_bash_sh=False),
}

# The systems AMD UG1144 lists for PetaLinux 2026.1 and 2026.2, with their point releases.
PETALINUX_HOSTS = {
    "ubuntu": ("22.04.3", "22.04.4", "22.04.5", "24.04.3"), "almalinux": ("8.10", "9.4"),
    "rocky": ("9.6",), "opensuse-leap": ("15.4",),
}

# Build-host packages the Yocto manual lists for Ubuntu and Debian, as commands we can look for.
COMMANDS = [
    "gcc", "g++", "make", "git", "chrpath", "cpio", "diffstat", "file", "gawk", "makeinfo",
    "python3", "socat", "tar", "unzip", "wget", "xz", "zstd", "locale",
]
# The package that brings a command, where the two names differ.
PACKAGE = {"g++": "build-essential", "makeinfo": "texinfo", "xz": "xz-utils", "locale": "locales"}


@dataclasses.dataclass
class Host:
    """Everything the rules look at. Tests build these by hand."""

    machine: str = "x86_64"
    os_name: str = "Ubuntu 24.04.3 LTS"
    os_id: str = "ubuntu"
    os_version: str = "24.04.3"
    cores: int = 16
    ram_gb: float = 32.0
    swap_gb: float = 8.0
    disk_gb: float = 400.0
    fs_type: str = "ext2/ext3"
    fs_case_sensitive: bool = True
    path: str = "/build"
    uid: int = 1000
    sh: str = "/usr/bin/bash"
    utf8_locale: bool = True
    userns_restricted: bool = False
    python: tuple[int, int] = (3, 12)
    gcc: int = 13
    missing: tuple[str, ...] = ()
    wsl: bool = False


@dataclasses.dataclass
class Finding:
    level: str  # OK, CHECK or STOP
    name: str
    measured: str
    says: str = ""


def judge(h: Host, flow: Flow) -> list[Finding]:
    """The rules. STOP: the build will fail or is unsupported. CHECK: it may work, slowly or badly."""
    out: list[Finding] = []

    def add(level: str, name: str, measured: str, says: str = "") -> None:
        out.append(Finding(level, name, measured, says))

    ok = h.machine == "x86_64"
    add("OK" if ok else "STOP", "processor", h.machine,
        "" if ok else "AMD's tools and its prebuilt cache are for x86_64 hosts. Use an x86_64 machine or VM.")
    if flow.needs_bash_sh:  # PetaLinux only: the Yocto Project's list is longer, and its manual has it
        listed = h.os_version in PETALINUX_HOSTS.get(h.os_id, ())
        add("OK" if listed else "CHECK", "system", h.os_name.removesuffix(" LTS"),
            "" if listed else "PetaLinux lists Ubuntu 22.04.3 to 22.04.5 and 24.04.3, AlmaLinux 8.10 and 9.4, "
            "Rocky Linux 9.6, openSUSE Leap 15.4.")
    add("STOP" if h.uid == 0 else "OK", "user", "root" if h.uid == 0 else f"uid {h.uid}",
        "BitBake and the PetaLinux installer refuse to run as root. Use a normal account." if h.uid == 0 else "")

    if h.disk_gb < flow.disk_gb / 2:
        add("STOP", "free disk", f"{h.disk_gb:.0f} GB",
            f"The documented minimum is {flow.disk_gb} GB. The build will stop part way with a full disk.")
    elif h.disk_gb < flow.disk_gb:
        add("CHECK", "free disk", f"{h.disk_gb:.0f} GB",
            f"Below the documented {flow.disk_gb} GB. One small image may fit, with INHERIT += \"rm_work\".")
    else:
        add("OK", "free disk", f"{h.disk_gb:.0f} GB")

    if h.ram_gb < flow.ram_gb * 0.9:  # an "8 GB" machine reports a little less than 8
        add("STOP" if h.ram_gb < flow.ram_gb * 0.5 else "CHECK", "memory", f"{h.ram_gb:.1f} GB",
            f"The documented minimum is {flow.ram_gb} GB. Expect compilers killed by the kernel; add RAM or swap.")
    else:
        add("OK", "memory", f"{h.ram_gb:.1f} GB")
    # Each parallel compiler wants memory of its own: a rule of thumb, not a documented limit.
    if h.ram_gb / h.cores < 1.0:
        add("CHECK", "memory per core", f"{h.ram_gb / h.cores:.2f} GB",
            "BitBake starts one job per core. Under about 1 GB each, lower BB_NUMBER_THREADS and PARALLEL_MAKE.")
    add("OK" if h.cores >= flow.cores else "CHECK", "cores", str(h.cores),
        "" if h.cores >= flow.cores else f"The documents ask for {flow.cores}. It works, and it is slow.")

    if h.fs_type.startswith("nfs"):
        add("STOP", "file system", h.fs_type, "TMPDIR cannot be on NFS. Build on a local disk.")
    elif h.fs_type in {"vfat", "msdos", "exfat", "ntfs", "fuseblk", "v9fs", "9p"} or not h.fs_case_sensitive:
        add("STOP", "file system", h.fs_type,
            "A Windows or macOS folder: wrong permissions, no case. Build inside the Linux disk (ext4 or xfs).")
    else:
        add("OK", "file system", h.fs_type)
    bad_path = " " in h.path or len(h.path) > 200
    add("CHECK" if bad_path else "OK", "path", h.path if len(h.path) < 50 else f"{len(h.path)} characters",
        "Spaces and very long paths break builds. Use something like /build/edf." if bad_path else "")

    is_bash = Path(h.sh).name == "bash"
    if flow.needs_bash_sh and not is_bash:
        add("CHECK", "/bin/sh", Path(h.sh).name,
            "PetaLinux wants bash: sudo ln -sf bash /bin/sh. Module 2 says why not dpkg-reconfigure.")
    else:
        add("OK", "/bin/sh", Path(h.sh).name)
    add("OK" if h.utf8_locale else "STOP", "locale", "en_US.utf8" if h.utf8_locale else "no en_US.utf8",
        "" if h.utf8_locale else "sudo locale-gen en_US.UTF-8, then export LC_ALL=en_US.UTF-8.")
    add("CHECK" if h.userns_restricted else "OK", "user namespaces",
        "restricted by AppArmor" if h.userns_restricted else "allowed",
        "BitBake cuts the network off from build tasks this way. See module 2 for the uid_map error."
        if h.userns_restricted else "")

    add("OK" if h.python >= flow.python else "STOP", "python3", ".".join(map(str, h.python)),
        "" if h.python >= flow.python else f"Needs {flow.python[0]}.{flow.python[1]} or newer: install the buildtools tarball.")
    add("OK" if h.gcc >= flow.gcc else "STOP", "gcc", str(h.gcc) if h.gcc else "not found",
        "" if h.gcc >= flow.gcc else f"Needs {flow.gcc} or newer: install the extended buildtools tarball.")
    if h.missing:
        pk = sorted({PACKAGE.get(m, m) for m in h.missing})
        add("STOP", "host tools", f"{len(h.missing)} missing", "sudo apt install " + " ".join(pk))
    else:
        add("OK", "host tools", f"all {len(COMMANDS)} found")
    if h.wsl:
        add("CHECK", "WSL 2", "yes", "Works for many people, and the Yocto Project does not test it. Stay off /mnt/c.")
    return out


# ---------------------------------------------------------------- reading this machine

def _run(*cmd: str) -> str:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, check=False).stdout.strip()
    except OSError:
        return ""


def _meminfo(key: str) -> float:
    m = re.search(rf"^{key}:\s+(\d+) kB", Path("/proc/meminfo").read_text(), re.M)
    return int(m.group(1)) * 1024 / GIB if m else 0.0


def probe(directory: str) -> Host:
    d = Path(directory).resolve()
    release = dict(
        line.split("=", 1) for line in Path("/etc/os-release").read_text().splitlines() if "=" in line
    )
    gcc = re.search(r"^(\d+)", _run("gcc", "-dumpversion"))
    userns = Path("/proc/sys/kernel/apparmor_restrict_unprivileged_userns")
    version = Path("/proc/version").read_text().lower()
    swapped = d.with_name(d.name.swapcase())
    return Host(
        machine=os.uname().machine,
        os_name=release.get("PRETTY_NAME", "unknown").strip('"'),
        os_id=release.get("ID", "unknown").strip('"'),
        # Ubuntu keeps its point release in VERSION ("24.04.3 LTS ..."), and VERSION_ID has only 24.04.
        os_version=max(release.get("VERSION", "").strip('"').split(" ")[0], release.get("VERSION_ID", "").strip('"'), key=len),
        cores=os.cpu_count() or 1,
        ram_gb=_meminfo("MemTotal"),
        swap_gb=_meminfo("SwapTotal"),
        disk_gb=shutil.disk_usage(d).free / 1e9,
        fs_type=_run("stat", "-f", "-c", "%T", str(d)),
        fs_case_sensitive=not (d.name.swapcase() != d.name and swapped.exists() and swapped.samefile(d)),
        path=str(d),
        uid=os.getuid(),
        sh=os.path.realpath("/bin/sh"),
        utf8_locale="en_us.utf8" in _run("locale", "-a").lower(),
        userns_restricted=userns.exists() and userns.read_text().strip() == "1",
        python=sys.version_info[:2],
        gcc=int(gcc.group(1)) if gcc else 0,
        missing=tuple(c for c in COMMANDS if not shutil.which(c)),
        wsl="microsoft" in version,
    )


def report(h: Host, flow_name: str) -> int:
    findings = judge(h, FLOWS[flow_name])
    print(f"{h.os_name}, checked for {flow_name}, building in {h.path}")
    for f in findings:
        print(f"  {f.level:<5}  {f.name:<16} {f.measured}")
        if f.says:
            print(f"         {f.says}")
    stops = sum(f.level == "STOP" for f in findings)
    checks = sum(f.level == "CHECK" for f in findings)
    print(f"{'NOT READY' if stops else 'READY'}: {stops} to fix, {checks} to look at")
    return 1 if stops else 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--flow", choices=FLOWS, default="petalinux")
    ap.add_argument("--dir", default=".", help="where you will build")
    a = ap.parse_args()
    sys.exit(report(probe(a.dir), a.flow))
