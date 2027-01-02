# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Read a Vivado log the way a tired engineer should: the few lines that matter, first.

    python3 vivado_triage.py vivado.log
    python3 vivado_triage.py build/vivado.log --top 5     show more of the warning counts

Exit code 0 means nothing here should stop you. Exit code 1 means look before you trust the build.
"""
from __future__ import annotations

import argparse
import re
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

MESSAGE = re.compile(r"^(INFO|WARNING|CRITICAL WARNING|ERROR): \[([A-Za-z_ .:-]+ ?[0-9-]+)\] (.*)")
LIMIT = re.compile(r"Message '([^']+)' appears (\d+) times and further instances")
SYNTH = re.compile(r"Synthesis finished with (\d+) errors, (\d+) critical warnings and (\d+) warnings")
WHERE = re.compile(r"\[([^\[\]]+\.(?:xdc|tcl|vhd|v|sv)):(\d+)\]\s*$")
# These say a constraint was read and then thrown away.
DROPPED = ("expects at least one object", "No valid object(s) found")


@dataclass
class Triage:
    count: Counter = field(default_factory=Counter)  # by severity
    ids: Counter = field(default_factory=Counter)  # by (severity, message ID)
    first: dict = field(default_factory=dict)  # (severity, ID) -> first text
    hidden: dict = field(default_factory=dict)  # IDs that hit the message limit
    dropped: list = field(default_factory=list)  # constraints that did not apply
    synth_warnings: int | None = None
    timing_failed: bool = False

    @property
    def stop(self) -> bool:
        return bool(self.count["ERROR"] or self.count["CRITICAL WARNING"] or self.timing_failed)


def triage(text: str) -> Triage:
    t = Triage()
    for line in text.splitlines():
        if m := SYNTH.search(line):
            t.synth_warnings = int(m[3])
        m = MESSAGE.match(line)
        if not m:
            continue
        severity, mid, body = m.groups()
        t.count[severity] += 1
        t.ids[severity, mid] += 1
        t.first.setdefault((severity, mid), body)
        if lim := LIMIT.search(body):
            t.hidden[lim[1]] = int(lim[2])
        if severity != "INFO" and any(d in body for d in DROPPED):
            at = WHERE.search(body)
            t.dropped.append(f"{Path(at[1].replace(chr(92), '/')).name}:{at[2]}" if at else body[:80])
        if "failed to meet the timing requirements" in body:
            t.timing_failed = True
    return t


def show(t: Triage, top: int) -> list[str]:
    c = t.count
    out = [f"{c['ERROR']} errors, {c['CRITICAL WARNING']} critical warnings, {c['WARNING']} warnings printed"]
    if t.synth_warnings is not None:
        out.append(f"synthesis counted {t.synth_warnings} warnings in all")
    for mid, n in t.hidden.items():
        out.append(f"only the first {n} of [{mid}] were printed: the log hides the rest")
    for severity in ("ERROR", "CRITICAL WARNING"):
        for (sev, mid), n in t.ids.most_common():
            if sev == severity:
                out.append(f"{severity} [{mid}] x{n}: {t.first[sev, mid][:110]}")
    if t.dropped:
        shown = ", ".join(t.dropped[:4]) + (", ..." if len(t.dropped) > 4 else "")
        out.append(f"CONSTRAINTS THAT DID NOT APPLY: {len(t.dropped)} ({shown})")
    if t.timing_failed:
        out.append("TIMING FAILED: the bitstream may still exist, and it may still seem to work")
    warnings = [(mid, n) for (sev, mid), n in t.ids.most_common() if sev == "WARNING"][:top]
    if warnings:
        out.append("most common warnings: " + ", ".join(f"[{mid}] x{n}" for mid, n in warnings))
    out.append("verdict: look before you trust this build" if t.stop else "verdict: nothing here should stop you")
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("log", type=Path)
    ap.add_argument("--top", type=int, default=3, help="how many kinds of warning to list")
    args = ap.parse_args()
    t = triage(args.log.read_text(encoding="utf-8", errors="replace"))
    print("\n".join(show(t, args.top)))
    return 1 if t.stop else 0


if __name__ == "__main__":
    sys.exit(main())
