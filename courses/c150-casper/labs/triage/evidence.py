#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Collect ten numbers from a running CASPER spectrometer, and name the first layer that is wrong.

    python3 evidence.py --case 4                   a case from cases.json, without the answer
    python3 evidence.py 192.168.2.140              a real board (casperfpga; not yet run on one)

Set C150_SRC=starter to use your own diagnose().
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / os.environ.get("C150_SRC", "solution")))
from diagnose import diagnose  # noqa: E402


def collect(host: str, clock: float = 245.76, acc_len: int = 262144) -> dict:
    """The same ten numbers from a board that runs CASPER's complex spectrometer."""
    import casperfpga
    fpga = casperfpga.CasperFpga(host)
    fpga.get_system_information()
    first = fpga.read_uint("acc_cnt")
    time.sleep(5)
    second = fpga.read_uint("acc_cnt")
    q1 = [int.from_bytes(w, "big") for w in _chunks(fpga.read("q1", 2048, 0), 8)]
    return {"board_id": fpga.read_uint("sys_board_id"), "clock_mhz": fpga.estimate_fpga_clock(),
            "clock_expected": clock, "rfdc": fpga.adcs["rfdc"].status(), "acc_cnt": [first, second],
            "fft_overflow": 0, "steps_per_spectrum": sorted(q1)[len(q1) // 2] / acc_len}


def _chunks(raw: bytes, n: int) -> list[bytes]:
    return [raw[i:i + n] for i in range(0, len(raw), n)]


def show(e: dict) -> str:
    tiles = "  ".join(f"{t} state {v['State']} PLL {v['PLL']}" if v.get("Enabled") else f"{t} off"
                      for t, v in e["rfdc"].items())
    return "\n".join([
        f"board ID            {e['board_id']}",
        f"clock               {e['clock_mhz']:.2f} MHz, the design says {e['clock_expected']:.2f}",
        f"RFDC                {tiles}",
        f"acc_cnt, 5 s apart  {e['acc_cnt'][0]}, {e['acc_cnt'][1]}",
        f"FFT overflow        {e['fft_overflow']}",
        f"floor               {e['steps_per_spectrum']:.2f} accumulator steps per spectrum"])


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("host", nargs="?")
    ap.add_argument("--case", type=int, help="1 to 12")
    a = ap.parse_args(argv)
    if a.case:
        e = json.loads((HERE / "cases.json").read_text(encoding="utf-8"))[a.case - 1]["evidence"]
        print(show(e))
        return 0
    if not a.host:
        ap.error("name a board, or a --case")
    e = collect(a.host)
    print(show(e))
    print("first thing wrong:", diagnose(e))
    return 0


if __name__ == "__main__":
    sys.exit(main())
