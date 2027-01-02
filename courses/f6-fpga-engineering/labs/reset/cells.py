#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Count what the reset is connected to in three versions of one pipeline.

    python cells.py

Needs Yosys (pip install yowasp-yosys). Shift registers are kept as flip-flops
here, so that the three versions can be compared one to one.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import f6lab  # noqa: E402

STYLES = ("all_reset", "commented", "split")


def count(style: str, srl: bool = False) -> dict:
    js = f6lab.synth([HERE / "styles" / f"{style}.sv"], "pipe", HERE / "build" / f"{style}{'_srl' if srl else ''}",
                     options="" if srl else "-nosrl")
    mod = json.loads(js.read_text())["modules"]["pipe"]
    rst = set(mod["ports"]["rst"]["bits"])
    cells = mod["cells"].values()
    for c in cells:                                      # nets that are only rst, inverted
        if c["type"] in ("LUT1", "INV") and set(c["connections"].get("I0", c["connections"].get("I", []))) & rst:
            rst = rst | set(c["connections"]["O"])
    ffs = [c for c in cells if c["type"].startswith("FD")]
    srls = [c for c in cells if c["type"].startswith("SRL")]
    def on(pins):
        return sum(any(set(c["connections"].get(p, [])) & rst for p in pins) for c in ffs)
    return {"registers": len(ffs), "on_reset": on(("R", "S", "CLR", "PRE")), "on_enable": on(("CE",)), "srl": len(srls)}


def main() -> int:
    print("                 registers   reset on R   reset on CE   loads of the reset   registers + SRLs if allowed")
    for s in STYLES:
        r, q = count(s), count(s, srl=True)
        print(f"{s:16}{r['registers']:10d}{r['on_reset']:13d}{r['on_enable']:14d}{r['on_reset'] + r['on_enable']:21d}"
              f"{q['registers']:20d} + {q['srl']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
