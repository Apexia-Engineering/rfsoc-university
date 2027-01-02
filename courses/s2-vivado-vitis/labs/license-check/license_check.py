# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Read a FlexNet license file and say what it will and will not do on this machine.

    python3 license_check.py ~/.Xilinx/Xilinx.lic
    python3 license_check.py Xilinx.lic --mac 3c:ec:ef:12:34:56     pretend to be another machine
    python3 license_check.py Xilinx.lic --today 2027-06-01          look ahead
    python3 license_check.py --host                                  only list this machine's host IDs

It reads the plain-text fields. It cannot check the signature, and it does not know which devices
a feature covers: Vivado's own license manager (vlm) is the judge. What it catches is the usual
trouble: a file made for another machine, a date in the past, or a server file used as if it were
a local one.
"""
from __future__ import annotations

import argparse
import datetime as dt
import re
import shlex
import sys
from dataclasses import dataclass, field
from pathlib import Path

MONTHS = {m: i + 1 for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split())}


@dataclass
class Line:
    """One FEATURE or INCREMENT line."""

    name: str
    daemon: str
    version: str  # the highest tool version this line allows
    expires: dt.date | None  # None means it never expires
    seats: str  # a number, or "uncounted" for a node-locked line
    hosts: list[str] = field(default_factory=list)


@dataclass
class LicenseFile:
    servers: list[tuple[str, str, str]] = field(default_factory=list)  # name, host ID, port
    lines: list[Line] = field(default_factory=list)


def norm_mac(text: str) -> str:
    return re.sub(r"[^0-9a-f]", "", text.lower())


def parse_date(text: str) -> dt.date | None:
    if text.lower() == "permanent" or text.endswith("-0") or text.endswith("-0000"):
        return None
    day, month, year = text.lower().split("-")
    return dt.date(int(year), MONTHS[month], int(day))


def parse(text: str) -> LicenseFile:
    """A backslash at the end of a line continues it; # starts a comment."""
    out = LicenseFile()
    for raw in re.sub(r"\\\s*\n", " ", text).splitlines():
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        words = shlex.split(raw, posix=True)
        key = words[0].upper()
        if key == "SERVER" and len(words) >= 3:
            out.servers.append((words[1], words[2], words[3] if len(words) > 3 else "not given"))
        elif key in ("FEATURE", "INCREMENT") and len(words) >= 6:
            hosts = [h for w in words[6:] if w.upper().startswith("HOSTID=") for h in w[7:].split()]
            out.lines.append(Line(words[1], words[2], words[3], parse_date(words[4]), words[5], hosts))
    return out


# Virtual machines often use addresses that look like a factory's. These are the makers' registered prefixes.
VIRTUAL = {
    "000569": "VMware", "000c29": "VMware", "001c14": "VMware", "005056": "VMware",
    "080027": "VirtualBox", "00155d": "Hyper-V",
}


def mac_notes(mac: str) -> str:
    """Bit 1 of the first byte marks a locally administered address: made up by software, not by a factory."""
    if int(mac[:2], 16) & 2:
        return "made by software (Docker, a VM, or Wi-Fi privacy), so it can change"
    if mac[:6] in VIRTUAL:
        return f"made by software ({VIRTUAL[mac[:6]]}), so it can change"
    return ""


def this_host() -> dict[str, str]:
    """Interface name to MAC, for every interface that has one."""
    out = {}
    for p in sorted(Path("/sys/class/net").glob("*/address")):
        mac = norm_mac(p.read_text(encoding="ascii", errors="ignore"))
        if len(mac) == 12 and int(mac, 16):
            out[p.parent.name] = mac
    return out


def judge(lic: LicenseFile, macs: set[str], today: dt.date) -> tuple[list[str], int]:
    """Say what the file is, then every problem. Returns the text and the number of problems."""
    say, bad = [], 0
    if not lic.lines:
        return ["no FEATURE or INCREMENT line: this is not a complete license file"], 1
    if lic.servers:
        name, host_id, port = lic.servers[0]
        say.append(f"floating license: run it on server {name} (host ID {host_id}, port {port})")
        say.append("on this machine, point at the server instead: XILINXD_LICENSE_FILE=<port>@<server>")
    else:
        say.append("node-locked license: it works on the machine whose host ID it names")
    for ln in lic.lines:
        when = "never expires" if ln.expires is None else f"expires {ln.expires} ({(ln.expires - today).days} days)"
        say.append(f"  {ln.name}: tool versions up to {ln.version}, {when}, seats {ln.seats}")
        if ln.expires is not None and ln.expires < today:
            say.append("    PROBLEM: the date has passed")
            bad += 1
        locked = [norm_mac(h) for h in ln.hosts if len(norm_mac(h)) == 12 and "=" not in h]
        if locked and not lic.servers:
            for h in locked:
                if mac_notes(h):
                    say.append(f"    PROBLEM: locked to {h}, an address {mac_notes(h)}")
                    bad += 1
            if not macs & set(locked):
                say.append(f"    PROBLEM: locked to {', '.join(locked)}, and no interface here has that address")
                bad += 1
    say.append(f"{bad} problem(s)")
    return say, bad


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", nargs="?", type=Path)
    ap.add_argument("--mac", action="append", help="use this MAC instead of the machine's own (repeatable)")
    ap.add_argument("--today", type=dt.date.fromisoformat, default=dt.date.today())
    ap.add_argument("--host", action="store_true", help="list this machine's host IDs and stop")
    args = ap.parse_args()
    if args.host or args.file is None:
        for name, mac in this_host().items():
            print(f"{name:<12} {mac}  {mac_notes(mac)}".rstrip())
        return 0
    macs = {norm_mac(m) for m in args.mac} if args.mac else set(this_host().values())
    text, bad = judge(parse(args.file.read_text(encoding="utf-8", errors="replace")), macs, args.today)
    print("\n".join(text))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
