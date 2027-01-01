#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""What frequencies does this clock-chip register file really make?

    python3 clock_file.py LMK04828_245.76.txt                  VCXO assumed at 160 MHz, as on the RFSoC 4x2
    python3 clock_file.py LMX2594_491.52.txt --input 245.76
    python3 clock_file.py LMK04828_245.76.txt LMX2594_491.52.txt   the second one is fed by the first

The files are TI TICS Pro exports: one 24-bit register write a line. PYNQ's xrfclk picks one by its
name, and never looks inside. This script looks inside. Register fields: TI data sheets SNAS605
(LMK04828) and SNAS696 (LMX2594).
"""
from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

LMK_VCO = {0: (2370.0, 2630.0), 1: (2920.0, 3080.0)}
LMX_VCO = (7500.0, 15000.0)
LMX_CHDIV = (2, 4, 6, 8, 12, 16, 24, 32, 48, 64, 72, 96, 128, 192, 256, 384, 512, 768)
FILE_TEXT = re.compile(r"0x([0-9A-Fa-f]{6})\s*$")


@dataclass
class Result:
    chip: str
    vco: float
    outputs: dict[str, float]
    notes: list[str] = field(default_factory=list)


def words(text: str) -> list[int]:
    return [int(m[1], 16) for line in text.splitlines() if (m := FILE_TEXT.search(line))]


def lmk04828(regs: list[int], vcxo: float = 160.0) -> Result:
    """13-bit address in bits 20 to 8, data in bits 7 to 0. The last write to an address wins."""
    r = {w >> 8 & 0x1FFF: w & 0xFF for w in regs}
    ref = vcxo * (2 if r[0x162] & 1 else 1) / ((r[0x160] & 0xF) << 8 | r[0x161])
    prescale = {0: 8, 1: 2}.get(r[0x162] >> 5, r[0x162] >> 5)
    n = (r[0x166] & 3) << 16 | r[0x167] << 8 | r[0x168]
    vco, which = ref * prescale * n, r[0x138] >> 5 & 3
    out = Result("LMK04828", vco, {})
    for k in range(7):
        out.outputs[f"CLKout{2 * k}"] = vco / ((r[0x100 + 8 * k] & 0x1F) or 32)
    out.outputs["SYSREF"] = vco / ((r[0x13A] & 0x1F) << 8 | r[0x13B])
    if which in LMK_VCO and not LMK_VCO[which][0] <= vco <= LMK_VCO[which][1]:
        out.notes.append(f"VCO{which} cannot run at {vco:g} MHz: it covers {LMK_VCO[which][0]:g} to {LMK_VCO[which][1]:g}")
    return out


def lmx2594(regs: list[int], osc: float = 245.76) -> Result:
    """Bit 23 is read or write, 0 in a file. 7-bit address in bits 22 to 16, data in bits 15 to 0."""
    r = {w >> 16: w & 0xFFFF for w in regs}
    pd = osc * (2 if r[9] >> 12 & 1 else 1) * (r[10] >> 7 & 0x1F) / ((r[12] & 0xFFF) * (r[11] >> 4 & 0xFF))
    den = r[38] << 16 | r[39]
    n = (r[34] & 7) << 16 | r[36]
    vco = pd * (n + (r[42] << 16 | r[43]) / den)
    div = LMX_CHDIV[r[75] >> 6 & 0x1F]
    out = Result("LMX2594", vco, {})
    for name, mux in (("RFoutA", r[45] >> 11 & 3), ("RFoutB", r[46] & 3)):
        if mux in (0, 1):
            out.outputs[name] = vco if mux else vco / div
    if not LMX_VCO[0] <= vco <= LMX_VCO[1]:
        out.notes.append(f"the VCO cannot run at {vco:g} MHz: it covers {LMX_VCO[0]:g} to {LMX_VCO[1]:g}")
    return out


def read(path: Path, source: float) -> Result:
    regs = words(path.read_text(encoding="utf-8"))
    chip = lmk04828 if "lmk04828" in path.name.lower() else lmx2594
    res = chip(regs, source)
    m = re.search(r"_(\d+(?:\.\d+)?)\.txt$", path.name)
    if m and not any(abs(f - float(m[1])) < 1e-3 for f in res.outputs.values()):
        res.notes.append(f"the name says {m[1]} MHz, and no output makes it")
    return res


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+", type=Path)
    ap.add_argument("--input", type=float, help="input of the first chip, MHz")
    args = ap.parse_args(argv)
    source, ok = args.input, True
    for path in args.files:
        is_lmk = "lmk04828" in path.name.lower()
        res = read(path, source or (160.0 if is_lmk else 245.76))
        print(f"{res.chip}: VCO {res.vco:g} MHz; " + ", ".join(f"{k} {v:g}" for k, v in res.outputs.items()))
        for note in res.notes:
            ok = False
            print("problem:", note)
        source = res.outputs.get("CLKout0")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
