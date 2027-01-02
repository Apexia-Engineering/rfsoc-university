#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""C/RTL co-simulation with g++ and Icarus Verilog, in the three steps UG1399 describes.

    python3 cosim.py                 your test bench, src/tb_energy.cpp, and the good RTL
    python3 cosim.py --bug 1         the same test bench and a broken RTL (1, 2 or 3)
    python3 cosim.py --all           the good one and all three broken ones

    1  The test bench runs with the C++ kernel. Every input of every call is saved.
    2  The RTL gets the saved inputs, in a Verilog simulator. Its results are saved.
    3  The test bench runs again, and each call returns the RTL's result instead.

Step 3 decides, and it looks at one thing only: what main() returns.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB.parent))
import hlslab  # noqa: E402

BUGS = {0: "no bug", 1: "the sum has 40 bits", 2: "the last sample is left out", 3: "the sum is never cleared"}
_built = {}


def test_bench():
    """The test bench, the kernel under another name, and the wrapper between them."""
    which = os.environ.get("H140_SRC", "src")
    if which not in _built:
        energy = LAB.parent / "energy"
        kernel = LAB / "build" / "kernel"
        kernel.mkdir(parents=True, exist_ok=True)
        (kernel / "energy.h").write_text((energy / "solution" / "energy.h").read_text())
        # The wrapper is called energy() now, so the C++ kernel needs another name.
        (kernel / "energy_cpp.cpp").write_text("#define energy energy_cpp\n" + (energy / "src" / "energy.cpp").read_text())
        _built[which] = hlslab.build(__file__, ["build/kernel/energy_cpp.cpp", "wrap.cpp", "tb_energy.cpp"], flags=[f"-I{kernel}"])
    return _built[which]


def cosim(bug: int = 0, echo: bool = False) -> dict:
    """Run the three steps. Returns what main() returned, twice, and what the RTL simulation measured."""
    run = test_bench()
    work = LAB / "build" / os.environ.get("H140_SRC", "src")
    for name in ("inputs.hex", "outputs.txt"):
        (work / name).unlink(missing_ok=True)

    os.environ["COSIM_PHASE"] = "capture"
    first = run()
    calls = len((work / "inputs.hex").read_text().split()) // 1024 if (work / "inputs.hex").exists() else 0
    out = {"bug": bug, "calls": calls, "csim": first.returncode, "latency": None, "interval": None}
    if not calls:
        return {**out, "post": None, "text": "the test bench never calls energy()"}

    sim = work / f"energy-{bug}-{calls}.vvp"
    subprocess.run(["iverilog", "-g2005", f"-Prtl_bench.BUG={bug}", f"-Prtl_bench.RUNS={calls}", "-s", "rtl_bench", "-o", str(sim),
                    str(LAB / "tb" / "rtl_bench.v"), str(LAB / "rtl" / "energy.v")], check=True)
    subprocess.run(["vvp", "-n", str(sim)], cwd=work, check=True, capture_output=True)
    rows = [tuple(map(int, r.split())) for r in (work / "outputs.txt").read_text().splitlines()]
    out["latency"] = sorted({r[1] for r in rows})
    out["interval"] = sorted({r[2] for r in rows[1:]})

    os.environ["COSIM_PHASE"] = "check"
    last = run()
    del os.environ["COSIM_PHASE"]
    return {**out, "post": last.returncode, "text": last.stdout}


def show(r: dict) -> str:
    gap = f"a new run every {' or '.join(map(str, r['interval']))}" if r["interval"] else "interval unknown, since there was only one run"
    return "\n".join([
        f"RTL: {BUGS[r['bug']]}",
        f"1  C simulation        {r['calls']} call(s) of energy(), main() returned {r['csim']}",
        f"2  RTL simulation      latency {' or '.join(map(str, r['latency'] or ['?']))} clocks, {gap}",
        f"3  check of the RTL    main() returned {r['post']}: {'PASS' if r['post'] == 0 else 'FAIL'}",
    ])


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--bug", type=int, default=0, choices=sorted(BUGS))
    ap.add_argument("--all", action="store_true")
    ap.add_argument("-v", "--verbose", action="store_true", help="also print what the test bench printed in step 3")
    a = ap.parse_args()
    bad = 0
    for bug in (sorted(BUGS) if a.all else [a.bug]):
        r = cosim(bug)
        print(show(r))
        if a.verbose:
            print("   | " + "\n   | ".join(r["text"].rstrip().splitlines()))
        print()
        bad += r["post"] != 0
    return 0 if a.all else int(bad)


if __name__ == "__main__":
    sys.exit(main())
