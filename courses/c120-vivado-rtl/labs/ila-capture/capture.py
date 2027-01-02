# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Load what `write_hw_ila_data -csv_file` writes: two header lines, then one line per sample."""
from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Capture:
    trigger: int  # the sample at which the trigger fired
    probes: dict[str, list[int]]  # name without path and without [31:0]: one value per sample
    widths: dict[str, int]

    def __len__(self) -> int:
        return len(next(iter(self.probes.values())))


def load(path: Path) -> Capture:
    rows = list(csv.reader(Path(path).read_text().splitlines()))
    names, radix, data = rows[0], rows[1], rows[2:]
    if not names[0].startswith("Sample in Buffer") or not radix[0].startswith("Radix"):
        raise ValueError(f"{path} does not look like a CSV file from write_hw_ila_data")
    probes, widths = {}, {}
    for col, name in enumerate(names):
        if col < 3:
            continue
        short = re.sub(r"\[\d+:\d+\]$", "", name).split("/")[-1]
        m = re.search(r"\[(\d+):(\d+)\]$", name)
        base = 16 if radix[col].strip().upper().startswith("HEX") else 2 if radix[col].strip().upper().startswith("BIN") else 10
        probes[short] = [int(r[col], base) for r in data]
        widths[short] = int(m[1]) - int(m[2]) + 1 if m else 1
    trigger = next(i for i, r in enumerate(data) if int(r[2]))
    return Capture(trigger, probes, widths)
