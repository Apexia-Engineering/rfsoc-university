#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Time one design with five constraint files, then again after the design grows.

    python compare.py            the table in F6 module 13
    python compare.py --report constraints/1-right.xdc      the full summary for one file

Uses Yosys for the netlist and this course's teaching timer, labs/sta.py. The
delays are round numbers, not AMD's. The timer does not move the hold check when
it sees a multicycle path, as Vivado does; labs/setup-hold/slack.py shows that.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import f6lab  # noqa: E402
import sta  # noqa: E402

FILES = sorted((HERE / "constraints").glob("*.xdc"))


def netlist(levels: int) -> Path:
    return f6lab.synth([HERE / "rtl" / "peak_n.sv"], "peak_n", HERE / "build" / f"n{levels}", {"N": levels})


def wrong_loads(data_ns: float, every: int, period_ns: float = 3.255) -> float:
    """Percent of answers that are wrong when the logic really takes data_ns."""
    with tempfile.TemporaryDirectory() as tmp:
        exe = f"{tmp}/sim.vvp"
        args = {"PERIOD_PS": round(period_ns * 1000), "DATA_PS": round(data_ns * 1000), "EVERY": every}
        subprocess.run(["iverilog", "-g2012", "-s", "tb_enabled_path", *[f"-Ptb_enabled_path.{k}={v}" for k, v in args.items()],
                        "-o", exe, str(HERE / "rtl" / "tb_enabled_path.sv")], check=True)
        wrong, total = subprocess.run(["vvp", "-n", exe], check=True, capture_output=True, text=True).stdout.split()
    return 100.0 * int(wrong) / int(total)


def row(t: sta.Timer) -> dict:
    """What the table shows about one constraint file."""
    peak = [q for q in t.paths if q.start.startswith("level_reg") and q.end.startswith("peak_reg")]
    relaxed = sorted({q.end.split("_reg")[0] for q in t.paths if "multicycle" in q.exception})
    return {"wns": t.wns, "failing": t.failing, "ignored": t.ignored,
            "peak": f"{peak[0].slack:.3f}" if peak else "not checked", "relaxed": ", ".join(relaxed) or "none"}


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--report", type=Path)
    p.add_argument("--levels", type=int, default=8)
    a = p.parse_args()
    if a.report:
        t = sta.load(netlist(a.levels), a.report)
        print(t.summary())
        print()
        print(t.path_report(t.paths[0]))
        return 0
    for n in (8, 16):
        js = netlist(n)
        print(f"peak of {n} levels")
        print("  constraints       WNS(ns)  failing  ignored   level to peak(ns)   registers given extra clocks")
        for f in FILES:
            r = row(sta.load(js, f))
            print(f"  {f.stem:15}{r['wns']:10.3f}{r['failing']:9d}{r['ignored']:9d}   {r['peak']:>17}   {r['relaxed']}")
        print()
    print("the logic really takes 7.93 ns at 3.255 ns a clock:")
    for every in (1, 2, 3, 4):
        print(f"  registers that load every {every} clock{'s' if every > 1 else ' '}: {wrong_loads(7.93, every):5.1f} % wrong answers")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
