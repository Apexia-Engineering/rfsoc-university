#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Run SymbiYosys on iq_pack with the properties in tests/ or solution/, and say what came back.

    python3 prove.py                      bounded check, proof and cover on the good design
    python3 prove.py --grade              then plant each bug of module 3 and look for it
    python3 prove.py --props solution     the reference properties instead of yours
    python3 prove.py --file deep/fifo.sv --top fifo --depth 5      any other file, bounded check only

Needs Yosys, SymbiYosys and the z3 solver. All three come from PyPI:
    pip install yowasp-yosys z3-solver
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB.parent))
import f3lab  # noqa: E402

DESIGN = LAB.parent / "cocotb-depth"


def tools() -> tuple[str, dict]:
    """The sby command and the environment it needs, or a message that says what to install."""
    env = dict(os.environ)
    env["PATH"] = os.pathsep.join([str(Path(sys.executable).parent), env["PATH"]])
    if not shutil.which("z3", path=env["PATH"]):
        raise SystemExit("z3 is not installed. Run: pip install z3-solver")
    for sby, yosys in (("sby", "yosys"), ("yowasp-sby", "yowasp-yosys")):
        if shutil.which(sby, path=env["PATH"]) and shutil.which(yosys, path=env["PATH"]):
            env.update(YOSYS=yosys, SMTBMC=f"{yosys}-smtbmc", WITNESS=f"{yosys}-witness")
            return sby, env
    raise SystemExit("SymbiYosys is not installed. Run: pip install yowasp-yosys")


def sby(name: str, mode: str, files: dict[str, str], top: str, depth: int) -> dict:
    """One run. Returns the status, the seconds it took, and what sby's summary said."""
    command, env = tools()
    work = LAB / "build" / name
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    for file, text in files.items():
        (work / file).write_text(text, encoding="utf-8")
    read = " ".join(f for f in files if f.endswith(".sv"))
    (work / "run.sby").write_text(
        f"[options]\nmode {mode}\ndepth {depth}\n[engines]\nsmtbmc z3\n"
        f"[script]\nread_verilog -sv -formal -DFORMAL {read}\nprep -top {top}\n"
        "[files]\n" + "\n".join(files) + "\n", encoding="utf-8")
    start = time.monotonic()
    out = subprocess.run([command, "-f", "-d", "out", "run.sby"], cwd=work, env=env, capture_output=True, text=True)
    text = out.stdout + out.stderr
    done = re.search(r"DONE \((\w+)", text)
    return {
        "status": done.group(1) if done else "ERROR",
        "seconds": time.monotonic() - start,
        "failed": re.findall(r"failed assertion \S+ at (\S+?):(\d+)\S*(?: step (\d+))?", text),
        "reached": [int(s) for s in re.findall(r"reached cover statement .* step (\d+)", text)],
        "unreached": re.findall(r"Unreached cover statement at \S+: (\S+?):(\d+)", text),
        "log": work / "out" / "logfile.txt", "trace": work / "out" / "engine_0" / "trace.vcd", "text": text,
    }


def line_of(files: dict[str, str], where: str, number: str) -> str:
    return files.get(where, "").splitlines()[int(number) - 1].split("//")[0].strip() if where in files else where


def inputs(tb: Path) -> list[tuple[str, int]]:
    """The input values of a one-step counterexample, as signed numbers, from the testbench sby writes."""
    found = re.findall(r"PI_(\w+) = (\d+)'b([01]+);", tb.read_text()) if tb.exists() else []
    return sorted((n, int(b, 2) - (int(b[0]) << int(w))) for n, w, b in found)


def check(name: str, files: dict[str, str], top: str, depth: int, modes=("bmc", "prove", "cover")) -> bool:
    ok = True
    for mode in modes:
        r = sby(f"{name}-{mode}", mode, files, top, depth)
        if mode == "cover":
            what = f"reached at step {', '.join(map(str, r['reached']))}" if r["reached"] else "nothing reached"
            lost = [line_of(files, f, n) for f, n in r["unreached"]]
        elif r["status"] == "UNKNOWN":
            what = "no counterexample from reset, but induction failed"
        elif r["failed"]:
            f, n, step = r["failed"][0]
            what = (f"step {step}: " if step else "") + line_of(files, f, n)
        elif r["status"] == "PASS":
            what = f"no counterexample in {depth} step{'s' if depth > 1 else ''}" if mode == "bmc" else "true for ever, by induction"
        else:
            what = next((s for s in r["text"].splitlines() if "ERROR" in s), "see the log")
        print(f"  {mode:<6} {r['status']:<8} {what}  ({r['seconds']:.1f} s)", flush=True)
        if r["status"] != "PASS":
            ok = False
            for line in lost if mode == "cover" else []:
                print(f"         never: {line}")
            for name, value in inputs(r["trace"].with_name("trace_tb.v")) if depth == 1 else []:
                print(f"         {name} = {value}")
            print(f"         log: {r['log'].relative_to(LAB)}")
    return ok


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--props", default="tests")
    ap.add_argument("--grade", action="store_true")
    ap.add_argument("--depth", type=int, default=10)
    ap.add_argument("--assume", help="one more assumption, such as 'm_tready'")
    ap.add_argument("--first", action="store_true", help="with --grade: bounded check only, and stop at the first bug missed")
    ap.add_argument("--file", type=Path)
    ap.add_argument("--top")
    args = ap.parse_args()

    if args.file:
        print(f"{args.top}, looking {args.depth} step{'s' if args.depth > 1 else ''} deep")
        return 0 if check(args.top, {args.file.name: args.file.read_text()}, args.top, args.depth, ("bmc",)) else 1

    design = (DESIGN / "rtl" / "iq_pack.sv").read_text()
    props = (LAB / args.props / "iq_pack_props.svh").read_text()
    if args.assume:
        props += f"\n    always_comb assume ({args.assume});\n"
    print(f"iq_pack, properties from {args.props}/" + (f", and assuming {args.assume}" if args.assume else ""))
    good = check("good", {"iq_pack.sv": design, "iq_pack_props.svh": props}, "iq_pack", args.depth,
                 ("bmc",) if args.first else ("bmc", "prove", "cover"))
    # With an extra assumption the cover may fail, and the point is to see what the grade says then.
    if not args.grade or not (good or args.assume):
        return 0 if good else 1

    bugs = f3lab.load_bugs(DESIGN / "bugs.yaml")["bugs"]
    caught = 0
    for bug in bugs:
        files = {"iq_pack.sv": f3lab.plant(design, bug["sv"], bug["name"]), "iq_pack_props.svh": props}
        r = sby(f"bug-{bug['name']}", "bmc", files, "iq_pack", args.depth)
        if r["status"] not in ("PASS", "FAIL"):
            raise SystemExit(f"{bug['name']}: sby says {r['status']}, see {r['log']}")
        hit = r["status"] == "FAIL"
        caught += hit
        says = f"step {r['failed'][0][2]}: {line_of(files, *r['failed'][0][:2])}" if r["failed"] else ""
        print(f"  {bug['name']:<16} {'caught' if hit else 'MISSED'}  {says}".rstrip(), flush=True)
        if args.first and not hit:
            return 1
    print(f"  grade: {'PASS' if caught == len(bugs) else 'FAIL'}, {caught} of {len(bugs)} planted bugs caught")
    return 0 if caught == len(bugs) else 1


if __name__ == "__main__":
    sys.exit(main())
