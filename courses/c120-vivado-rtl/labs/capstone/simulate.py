#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Run the capstone's acceptance tests on the RTL, before there is a bitstream. 120 module 15.

    python3 simulate.py build/rtl-capture       simulate, write a capture folder, judge it
    python3 simulate.py build/b --adc b         the same through the other converter of the tile

Verilator turns analyzer_path and the shared core into a C++ program. Simulated samples go in
where the RF-ADC would send them, the answers come out through AXI4-Lite, and the same
acceptance.py that will judge your board judges them. Test 6 asks for 60 seconds on a board,
which no simulation can give, so it says MISSING here.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

LAB = Path(__file__).resolve().parent
CORE = LAB.parents[3] / "capstone"
sys.path.insert(0, str(CORE / "model"))
import acceptance as acc  # noqa: E402
import spectrum_model as model  # noqa: E402


def build(work: Path) -> Path:
    """Compile, but only when a source is newer than the program."""
    exe = work / "obj" / "Vanalyzer_path"
    sources = [LAB / "tb" / "bench.cpp", LAB / "tb" / "analyzer_path.v", LAB / "hdl" / "iq_select.v",
               *sorted((CORE / "rtl").glob("*.sv")), CORE / "rtl" / "spectrum_core.v"]
    if exe.exists() and all(exe.stat().st_mtime > s.stat().st_mtime for s in sources):
        return exe
    work.mkdir(parents=True, exist_ok=True)
    cmd = ["verilator", "--cc", "--exe", "--build", "-j", "2", "-O3", "-CFLAGS", "-O2", "-Wno-fatal", "-Wno-PINCONNECTEMPTY",
           "--top-module", "analyzer_path", "-Mdir", str(work / "obj"), *map(str, sources)]
    done = subprocess.run(cmd, capture_output=True, text=True)
    if done.returncode:
        raise RuntimeError(done.stdout[-3000:] + done.stderr[-3000:])
    return exe


def run(exe: Path, work: Path, name: str, i: np.ndarray, q: np.ndarray, avg_log2: int, runs: int = 1,
        adc_b: bool = False) -> tuple[np.ndarray, dict]:
    raw = work / f"{name}.iq"
    np.stack([i, q], axis=1).astype("<i2").tofile(raw)
    out = work / f"{name}.u64"
    cmd = [str(exe), str(raw), str(avg_log2), str(out), str(runs), *(["b"] if adc_b else [])]
    done = subprocess.run(cmd, capture_output=True, text=True, check=True)
    return np.fromfile(out, dtype="<u8"), json.loads(done.stdout)


def capture(work: Path, adc_b: bool = False, floor_log2: int = 8) -> tuple[acc.Capture, dict]:
    """The same signals acceptance.py --simulate uses, through the RTL instead of the model."""
    exe = build(work)
    n, amp = model.NFFT, 0.25
    cap = acc.Capture(flow="120, RTL in simulation", source="simulated")
    i, q = model.simulate([(acc.TONE_MHZ, amp)], (n << 4) + 4096, seed=1)
    tone, info = run(exe, work, "tone", i, q, 4, adc_b=adc_b)
    cap.identity(info["id"])
    cap.tone(tone, acc.lab_101_level(acc.TONE_MHZ, amp))
    pair = (acc.TONE_MHZ - acc.SPLIT_MHZ / 2, acc.TONE_MHZ + acc.SPLIT_MHZ / 2)
    i, q = model.simulate([(f, amp / 2) for f in pair], (n << 4) + 4096, seed=2)
    cap.two_tones(run(exe, work, "pair", i, q, 4, adc_b=adc_b)[0], pair)
    i, q = model.simulate([], (n << floor_log2) + 4096, seed=3)
    one, _ = run(exe, work, "floor1", i, q, 0, adc_b=adc_b)
    many, last = run(exe, work, "floor256", i, q, floor_log2, adc_b=adc_b)
    cap.floor(one, many)
    return cap, info | {"floor_status": last["status"], "floor_frames": last["frames"]}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder", type=Path)
    ap.add_argument("--adc", choices=["a", "b"], default="a")
    a = ap.parse_args(argv)
    cap, info = capture(LAB / "build", a.adc == "b")
    cap.save(a.folder)
    verdicts = acc.judge(cap)
    print(acc.report(cap, verdicts))
    print(f"STATUS {info['status']:04b} after {info['clocks']} clocks, PEAK_BIN {info['peak_bin']}")
    return 0 if all(v.passed for v in verdicts if v.number != 6) else 1


if __name__ == "__main__":
    raise SystemExit(main())
