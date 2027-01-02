#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The S5 smoke test: program the platform design, then prove the link, the clock and the logic.

    python3 smoke.py 127.0.0.1 --fpg build/sim_platform.fpg        the simulated board
    python3 smoke.py 192.168.2.140 --fpg rfsoc4x2_tut_platform.fpg   a real one

Each line states what was read and the range it had to fall in. Exit code 0 means every check
passed. Uses casperfpga if it is installed, and minikatcp.py if it is not.
"""
from __future__ import annotations

import argparse
import sys
import time

WRAP = 2**32
BOARD_ID = {"rfsoc4x2": 166, "zcu208": 161, "zcu216": 160}      # casperfpga's platform table


def expected_clock(fpg: str) -> tuple[str, float]:
    """The platform and fabric clock this file was built for. It is in the header: do not guess it."""
    board, mhz = "", 0.0
    with open(fpg, "rb") as f:
        for raw in f:
            line = raw.decode("latin-1").rstrip("\n")
            if line == "?quit":
                break
            word = line.split("\t")
            if len(word) == 5 and word[2] == "xps:xsg":
                board = word[4].split(":")[0] if word[3] == "hw_sys" else board
                mhz = float(word[4]) if word[3] == "clk_rate" else mhz
    if not mhz:
        raise SystemExit(f"{fpg} does not say what clock it was built for. Is it an RFSoC .fpg?")
    return board, mhz


def timed_clock(fpga, seconds: float = 2.0) -> float:
    """Fabric clock in MHz from two counter reads, timed here, so the network delay cancels.

    Each count is taken somewhere between sending the request and getting the answer. Of five
    tries, the one with the shortest round trip pins that moment down best.
    """
    def sample():
        tries = []
        for _ in range(5):
            sent = time.perf_counter()
            count = fpga.read_uint("sys_clkcounter")
            back = time.perf_counter()
            tries.append((back - sent, count, (sent + back) / 2))
        return min(tries)[1:]
    c0, t0 = sample()
    time.sleep(seconds)
    c1, t1 = sample()
    return ((c1 - c0) % WRAP) / (t1 - t0) / 1e6


def pick(names: list[str], *choices: str) -> str:
    for c in choices:
        if c in names:
            return c
    raise SystemExit(f"none of {choices} in this design. It has: {', '.join(names)}")


def checks(fpga, board: str, want_mhz: float):
    """Yield (name, passed, what was seen)."""
    names = fpga.listdev()
    yield "registers", "sys_board_id" in names, f"{len(names)} listed"
    got, want = fpga.read_uint("sys_board_id"), BOARD_ID.get(board)
    yield "board ID", got == want, f"{got}, expected {want} for {board}"

    held = []
    for value in (0x00000000, 0xFFFFFFFF, 0xDEADBEEF, 0x00000001):
        try:
            fpga.write_int("sys_scratchpad", value)
            held.append(fpga.read_uint("sys_scratchpad") == value)
        except ValueError:                                       # write_int reads back and complains
            held.append(False)
    yield "scratchpad", all(held), f"{sum(held)} of {len(held)} patterns held"
    if got != want or not all(held):
        print("stop  the registers cannot be trusted, so nothing read from them means anything")
        return

    mhz = timed_clock(fpga)
    err = (mhz / want_mhz - 1) * 100
    yield "fabric clock", abs(err) < 0.5, f"{mhz:.3f} MHz, {err:+.3f} % from the {want_mhz} MHz in the .fpg"

    a, b = pick(names, "ain", "a"), pick(names, "bin", "b")
    fpga.write_int(a, 15)
    fpga.write_int(b, 35)
    total = fpga.read_uint("sum_a_b")
    yield "adder", total == 50, f"15 + 35 = {total}"

    ctrl = pick(names, "counter_ctrl", "counter_control")
    fpga.write_int(ctrl, 2)
    zero = fpga.read_uint("counter_value")
    fpga.write_int(ctrl, 1)
    t0 = time.perf_counter()
    time.sleep(0.5)
    fpga.write_int(ctrl, 0)
    span = time.perf_counter() - t0
    one, two = fpga.read_uint("counter_value"), fpga.read_uint("counter_value")
    ran = 0.5 * want_mhz * 1e6 * 0.98 <= one <= span * want_mhz * 1e6 * 1.02 + 0.1 * want_mhz * 1e6
    yield "counter", zero == 0 and one == two and ran, f"reset {zero}, after about 0.5 s {one}, still {two}"


def connect(host: str, port: int, client: str):
    if client != "mini":
        try:
            import casperfpga
            return casperfpga.CasperFpga(host, port), "casperfpga " + casperfpga.__version__
        except ImportError:
            if client == "casperfpga":
                raise SystemExit("casperfpga is not installed in this Python. See module 6.")
    from minikatcp import MiniFpga
    return MiniFpga(host, port), "minikatcp"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("host")
    ap.add_argument("--fpg", required=True)
    ap.add_argument("--port", type=int, default=7147)
    ap.add_argument("--client", choices=["auto", "casperfpga", "mini"], default="auto")
    args = ap.parse_args()
    board, mhz = expected_clock(args.fpg)
    fpga, name = connect(args.host, args.port, args.client)
    print(f"client      {name}")
    fpga.upload_to_ram_and_program(args.fpg)
    print(f"programmed  {args.fpg}")
    bad = 0
    for what, ok, seen in checks(fpga, board, mhz):
        print(f"{'PASS' if ok else 'FAIL'}  {what:<13} {seen}")
        bad += not ok
    print("all checks passed" if not bad else f"{bad} check(s) failed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
