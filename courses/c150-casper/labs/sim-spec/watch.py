#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Start the simulated spectrometer the way CASPER's script does, and print what the counters do.

    python3 watch.py                      an accumulation length of 2^18, for 6 seconds
    python3 watch.py --then 4096          the same, then a shorter length without a reset
"""
import argparse
import tempfile
from pathlib import Path

from fpg import make_fpg
from minicasper import connect
from specboard import SpecBoard, VirtualClock


def follow(board, fpga, seconds: float, zero: float) -> None:
    end, last = board.clock.time() + seconds, None
    while board.clock.time() < end:
        now = fpga.read_uint("sync_cnt"), fpga.read_uint("acc_cnt")
        if now != last:
            print(f"{board.clock.time() - zero:7.2f} s   sync_cnt {now[0]}   acc_cnt {now[1]:<4}  spectra in the BRAMs {board.spectra:,}")
            last = now
        board.clock.sleep(0.01)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--acc-len", type=int, default=1 << 18)
    ap.add_argument("--then", type=int, help="a second accumulation length, written while it runs")
    args = ap.parse_args()
    board = SpecBoard(VirtualClock())                   # virtual time: six seconds pass at once
    fpga = connect(board)
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "sim_spec.fpg").write_bytes(make_fpg())
        fpga.upload_to_ram_and_program(str(Path(d) / "sim_spec.fpg"))
    board.clock.sleep(1.5)
    fpga.write_int("acc_len", args.acc_len)
    fpga.write_int("cnt_rst", 1)
    fpga.write_int("cnt_rst", 0)
    zero = board.clock.time()
    print("time since the reset")
    follow(board, fpga, 4.0 if args.then is None else 3.2, zero)
    if args.then is not None:
        fpga.write_int("acc_len", args.then)
        print(f"{board.clock.time() - zero:7.2f} s   acc_len is now {args.then}, no reset")
        before = fpga.read_uint("acc_cnt")
        while fpga.read_uint("acc_cnt") == before:
            board.clock.sleep(0.01)
        print(f"{board.clock.time() - zero:7.2f} s   acc_cnt moves again")
