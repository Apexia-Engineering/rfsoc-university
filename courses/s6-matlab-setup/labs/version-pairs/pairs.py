#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Say what a MATLAB and Vivado pair can do together, from the vendors' own tables.

    python3 pairs.py --matlab R2025b --vivado 2026.1
    python3 pairs.py --matlab R2025b --vivado 2026.1 --board ZCU208
    python3 pairs.py --table           both tables
    python3 pairs.py --search          every pair that suits HDL Coder and Model Composer at once

The tables are in pairs.json, with the page each one came from and the day it was checked.
Vendors change them with every release: open the page before you install.
"""
from __future__ import annotations

import argparse
import json
import re
from dataclasses import dataclass
from pathlib import Path

DATA = json.loads((Path(__file__).resolve().parent / "pairs.json").read_text(encoding="utf-8"))
HDL = DATA["hdl_coder"]["tested_vivado"]
COMPOSER = DATA["model_composer"]["matlab"]
UPDATE_6 = DATA["model_composer"]["needs_update_6"]
SOC_BOARDS = DATA["soc_blockset_rfsoc_boards"]["boards"]


@dataclass
class Verdict:
    job: str
    call: str            # yes, no, check
    why: str


def vivado_key(v: str) -> tuple[int, int]:
    year, minor = v.split(".")
    return int(year), int(minor)


def judge(matlab: str, vivado: str, board: str = "RFSoC4x2") -> list[Verdict]:
    """What this pair can do. The order is the order the jobs come up in a project."""
    if not re.fullmatch(r"R20\d\d[ab]", matlab):
        raise ValueError(f"{matlab}: a MATLAB release looks like R2025b")
    if not re.fullmatch(r"20\d\d\.\d", vivado):
        raise ValueError(f"{vivado}: a Vivado release looks like 2026.1")
    out = [Verdict("Generate HDL, then build it in Vivado yourself", "yes",
                   "HDL Coder writes plain VHDL or Verilog. Vivado never meets MATLAB, so any release will do.")]

    tested = HDL.get(matlab)
    if tested is None:
        out.append(Verdict("HDL Coder drives Vivado", "check", f"{matlab} is not in our table. Open the source page."))
    elif tested == vivado:
        out.append(Verdict("HDL Coder drives Vivado", "yes", f"{matlab} was tested with Vivado {tested}."))
    elif vivado_key(vivado) > vivado_key(tested):
        out.append(Verdict("HDL Coder drives Vivado", "no",
                           f"{matlab} was tested up to Vivado {tested}. It can be told to allow {vivado}, "
                           "and MathWorks advises against it."))
    else:
        out.append(Verdict("HDL Coder drives Vivado", "check",
                           f"{matlab} was tested with Vivado {tested}. Older ones usually work for plain synthesis; "
                           "reference designs want the exact version."))

    supported = COMPOSER.get(vivado)
    if supported is None:
        out.append(Verdict("Vitis Model Composer", "check", f"Vivado {vivado} is not in our table. Open UG1483."))
    elif matlab in supported:
        note = " with Update 6 or later" if matlab in UPDATE_6.get(vivado, []) else ""
        out.append(Verdict("Vitis Model Composer", "yes", f"AMD lists {matlab}{note} for {vivado}."))
    else:
        out.append(Verdict("Vitis Model Composer", "no", f"{vivado} supports {', '.join(supported)}, not {matlab}."))

    if board.upper() in SOC_BOARDS:
        call = out[1].call
        out.append(Verdict(f"SoC Blockset builds for the {board}", call,
                           "A supported board. " + ("The Vivado version is the only question left: see above."
                                                    if call != "yes" else "The pair suits it too.")))
    else:
        out.append(Verdict(f"SoC Blockset builds for the {board}", "no",
                           f"Its RFSoC boards are {', '.join(SOC_BOARDS)}. Generate an IP core for the generic "
                           "platform and place it in your own Vivado design."))
    return out


def both() -> list[tuple[str, str]]:
    """Every (MATLAB, Vivado) pair where HDL Coder's tested Vivado is also a Model Composer that
    supports that MATLAB."""
    return [(m, v) for m, v in HDL.items() if m in COMPOSER.get(v, [])]


def table() -> str:
    lines = [f"Checked {DATA['checked']}", "", "MATLAB    HDL Coder tested with    Model Composer versions that support it"]
    for m, v in HDL.items():
        mc = [c for c, ms in COMPOSER.items() if m in ms]
        lines.append(f"{m:<10}Vivado {v:<18}{', '.join(mc) or 'none in the table'}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--matlab", help="a release such as R2025b")
    ap.add_argument("--vivado", help="a version such as 2026.1")
    ap.add_argument("--board", default="RFSoC4x2")
    ap.add_argument("--table", action="store_true")
    ap.add_argument("--search", action="store_true")
    args = ap.parse_args(argv)
    if args.table:
        print(table())
        return 0
    if args.search:
        found = both()
        print(f"{len(HDL)} MATLAB releases checked. Pairs that suit HDL Coder's Vivado integration and "
              f"Model Composer at once: {len(found)}")
        for m, v in found:
            print(f"  {m} with Vivado {v}")
        return 0
    if not (args.matlab and args.vivado):
        ap.error("give --matlab and --vivado, or --table, or --search")
    print(f"{args.matlab} with Vivado {args.vivado}")
    for r in judge(args.matlab, args.vivado, args.board):
        print(f"  {r.call.upper():<6}{r.job}\n        {r.why}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
