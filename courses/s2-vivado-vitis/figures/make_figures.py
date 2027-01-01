#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Make the figure of S2. It is arithmetic, not a measurement.

    python3 figures/make_figures.py

Writes the JSON next to this script and prints the numbers the lessons quote.
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
# Bits in a full, uncompressed bitstream: AMD UG1085, PL Bitstream, Table 1.
BITS = {"XCZU48DR": 275_498_848, "XCZU7": 154_488_736, "XCZU1": 23_764_960}


def jtag_time() -> dict:
    """JTAG moves one bit on each cycle of TCK, so time = bits / frequency and never less."""
    mhz = [1 + 0.25 * i for i in range(117)]  # 1 to 30 MHz
    series = []
    for name, bits in BITS.items():
        shown = [(f, round(bits / (f * 1e6), 3)) for f in mhz if bits / (f * 1e6) <= 60]  # stay inside the axes
        series.append({"name": name, "x": [f for f, _ in shown], "y": [t for _, t in shown]})
    at15 = BITS["XCZU48DR"] / 15e6
    return {
        "settings": "ONE BIT PER TCK · UNCOMPRESSED · CALCULATED",
        "x": {"label": "TCK frequency (MHz)", "min": 0, "max": 30},
        "y": {"label": "Shortest possible time (s)", "min": 0, "max": 60},
        "marks": [{"x": 15, "y": round(at15, 2), "label": f"{at15:.1f} s at 15 MHz"}],
        "series": series,
    }


if __name__ == "__main__":
    (HERE / "jtag-time.json").write_text(json.dumps(jtag_time(), separators=(",", ":")) + "\n", encoding="utf-8")
    for name, bits in BITS.items():
        print(f"{name:<9} {bits / 8e6:6.2f} MB  " + "  ".join(f"{f:g} MHz {bits / f / 1e6:6.2f} s" for f in (6, 10, 15, 30)))
