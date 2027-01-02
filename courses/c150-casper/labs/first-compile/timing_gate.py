#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Refuse a CASPER build that missed its timing. CASPER's own scripts print a warning and go on.

    python3 timing_gate.py my_design/vivado.log && cp my_design/outputs/*.fpg /srv/designs/

Exit code 0: setup and hold are both met. 1: one is not. 2: the log has no timing result, so the
build did not get that far. The lines are the ones that toolflow.py prints at the end of a build.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

LINE = re.compile(r"(No timing violations|ERROR: Found timing violations) => (Worst|Total) (Negative|Hold) Slack: (-?[\d.]+) ns")


def slacks(log: str) -> dict[str, float]:
    """The last value of each figure in the log: {'Worst Negative': 0.123, 'Worst Hold': 0.011, ...}"""
    return {f"{a} {b}": float(v) for _, a, b, v in LINE.findall(log)}


def verdict(log: str) -> tuple[int, str]:
    found = slacks(log)
    if "Worst Negative" not in found or "Worst Hold" not in found:
        return 2, "no timing result in this log: the build stopped before the end"
    text = ", ".join(f"{k.replace('Negative', 'setup').lower()} slack {v:+.3f} ns" for k, v in sorted(found.items(), reverse=True))
    bad = found["Worst Negative"] < 0 or found["Worst Hold"] < 0
    return (1, "DO NOT LOAD: " + text) if bad else (0, "timing met: " + text)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    code, text = verdict(Path(sys.argv[1]).read_text(errors="replace"))
    print(text)
    sys.exit(code)
