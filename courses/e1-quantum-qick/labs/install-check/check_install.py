#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""E1 module 3: what is installed here, and does it fit together?

    python3 check_install.py                          on a laptop: Python packages only
    python3 check_install.py --board                  on a board: loads the firmware that comes with qick
    python3 check_install.py --board --bit /home/xilinx/fw/qick_4x2.bit

On a board, use a terminal inside Jupyter: it runs as root and with the environment that the notebooks have.

`judge()` holds the rules and needs no board: give it what soc.get_cfg() returned.
"""
from __future__ import annotations

import argparse
from importlib.metadata import PackageNotFoundError, version


def number(text: str) -> tuple[int, ...]:
    return tuple(int(x) for x in text.split(".")[:2] if x.isdigit())


def judge_versions(pynq: str | None, qick: str | None) -> list[str]:
    says = []
    if qick is None:
        says.append("qick is not installed: pip install qick")
    if pynq is not None and number(pynq) >= (3, 1):
        says.append(f"PYNQ {pynq}: QICK refuses to start on PYNQ 3.1 and later. Use an SD card with 2.7 or 3.0.1")
    return says


def api(cfg: dict) -> str:
    """Which Python classes this firmware understands."""
    kind = cfg["tprocs"][0]["type"]
    return {"axis_tproc64x32_x8": "v1: AveragerProgram", "qick_processor": "v2: AveragerProgramV2"}.get(kind, f"unknown: {kind}")


def judge(cfg: dict) -> list[str]:
    """Contradictions inside one board description."""
    says, ref = [], cfg["refclk_freq"]
    for kind, units in (("generator", cfg["gens"]), ("readout", cfg["readouts"])):
        for i, u in enumerate(units):
            if abs(u["fs"] - ref * u["fs_mult"] / u["fs_div"]) > 1e-3:
                says.append(f"{kind} {i}: {u['fs']} MSPS is not {u['fs_mult']}/{u['fs_div']} times the {ref} MHz reference")
    if not cfg["gens"] or not cfg["readouts"]:
        says.append("no generators or no readouts: this is not a complete firmware")
    return says


def installed(name: str) -> str | None:
    try:
        return version(name)
    except PackageNotFoundError:
        return None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--board", action="store_true", help="also load a firmware and read it back")
    ap.add_argument("--bit", default=None, help="a firmware other than the one inside the qick package")
    args = ap.parse_args()
    found = {name: installed(name) for name in ("qick", "pynq", "numpy")}
    print("  ".join(f"{k} {v or 'missing'}" for k, v in found.items()))
    says = judge_versions(found["pynq"], found["qick"])
    if args.board and not says:
        from qick import QickSoc                                            # only works on a board

        soc = QickSoc(bitfile=args.bit)
        cfg = soc.get_cfg()
        print(soc)
        print(f"\nThis firmware runs programs for tProc {api(cfg)}")
        says += judge(cfg)
    for line in says:
        print("PROBLEM:", line)
    print("nothing to complain about" if not says else f"{len(says)} problem(s)")
    return bool(says)


if __name__ == "__main__":
    raise SystemExit(main())
