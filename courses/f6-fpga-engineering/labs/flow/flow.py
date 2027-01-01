# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The build flow in miniature, on free tools: read, synthesize, time, judge.

    python flow.py                      build peak_meter and judge every stage
    python flow.py --xdc other.xdc      with other constraints
    python flow.py --keep               use the last netlist, redo only the timing

Each stage answers one question. The first bad answer stops the build, which is
the habit to copy into your Vivado scripts.
"""
import argparse
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB.parent))     # the helpers shared by the F6 labs

import f6lab  # noqa: E402
import sta  # noqa: E402
import xdc  # noqa: E402

TOP = "peak_meter"


def stop(stage: str, why: str) -> int:
    print(f"\nSTOP at {stage}: {why}")
    return 1


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--xdc", type=Path, default=LAB / "constraints" / f"{TOP}.xdc")
    ap.add_argument("--keep", action="store_true", help="skip synthesis and reuse the last netlist")
    a = ap.parse_args()
    out = f6lab.build_root(LAB, "flow")

    # 1. Read: are all the inputs here, and do the constraints parse?
    src = f6lab.source(LAB, TOP)
    print(f"1 read       {src.name} and {a.xdc.name}")
    try:
        commands = xdc.read(a.xdc)
    except (OSError, xdc.XdcError) as e:
        return stop("read", str(e))

    # 2. Synthesize: did the code become the hardware you expected?
    js = out / f"{TOP}.json"
    if not (a.keep and js.exists()):
        f6lab.synth([src], TOP, out)
    nl = sta.Netlist(js)
    u = nl.utilization()
    print(f"2 synthesize {u['LUT as logic']} LUTs, {u['Registers']} registers, {u['Latches']} latches, "
          f"{u['Carry cells']} carry cells, {len(nl.control_sets())} control sets")
    if u["Latches"]:
        return stop("synthesis", f"{u['Latches']} latches, and this design should have none")

    # 3. Time: does every path fit in the clock period, and was every path checked?
    t = sta.Timer(nl, commands).analyze()
    print("3 time       " + (f"WNS {t.wns:.3f} ns over {len(t.paths)} endpoints" if t.paths else "no path has a requirement"))
    if t.no_clock:
        return stop("timing", f"{len(t.no_clock)} registers with no clock, so nothing was checked")
    if t.wns < 0:
        return stop("timing", f"{t.failing} endpoints fail, worst {t.wns:.3f} ns")

    (out / "timing.txt").write_text(t.summary() + "\n\n" + t.path_report(t.paths[0]) + "\n", encoding="utf-8")
    (out / "utilization.txt").write_text(sta.utilization_report(nl) + "\n", encoding="utf-8")
    print(f"4 reports    {out.relative_to(LAB)}/timing.txt and utilization.txt")
    print("\nGOOD: every stage passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
