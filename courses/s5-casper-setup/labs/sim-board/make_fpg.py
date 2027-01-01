#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Write a practice .fpg for the simulated board: the layout of a real one, an empty bitstream.

    python3 make_fpg.py build/sim_platform.fpg
    python3 make_fpg.py build/sim_zcu208_numbers.fpg --clk 250 --pl 125

An .fpg is a text header (registers, then facts about the design), the line ?quit, and the
gzip-compressed configuration data. The registers and addresses here are the ones the CASPER
toolflow gives the RFSoC 4x2 platform tutorial. The configuration data is zeros with a sync word
and the chip's ID, so this file can never configure a real FPGA.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
from pathlib import Path

BIN_BYTES = 34_437_356          # configuration data of every CASPER RFSoC design we measured
SYNC = bytes.fromhex("aa995566")
WRITE_IDCODE = bytes.fromhex("30018001")
IDCODE_ZU48DR = bytes.fromhex("04aa5093")

# name, direction seen from the processor, address, bytes
REGISTERS = [
    ("ain", "From Processor", 0xA0000000, 4),
    ("bin", "From Processor", 0xA0000004, 4),
    ("counter_ctrl", "From Processor", 0xA0000008, 4),
    ("counter_value", "To Processor", 0xA000000C, 4),
    ("sum_a_b", "To Processor", 0xA0000010, 4),
    ("sys", None, 0xA0000020, 32),
    ("sys_board_id", None, 0xA0000020, 4),
    ("sys_rev", None, 0xA0000024, 4),
    ("sys_rev_rcs", None, 0xA000002C, 4),
    ("sys_scratchpad", None, 0xA0000030, 4),
    ("sys_clkcounter", None, 0xA0000034, 4),
]


def header(clk_mhz: float = 245.76, pl_mhz: float = 122.88) -> bytes:
    """The text part, without the checksums and ?quit."""
    lines = ["#!/bin/kcpfpg", "?uploadbin"]
    lines += [f"?register\t{n}\t0x{addr:08x}\t0x{size:x}" for n, _, addr, size in REGISTERS]

    def meta(name, tag, key, value):
        lines.append("?meta\t" + "\t".join(str(x).replace(" ", "\\_") for x in (name, tag, key, value)))

    for key, value in [("hw_sys", "rfsoc4x2:xczu48dr"), ("clk_src", "adc_clk"), ("clk_rate", clk_mhz), ("pl_clk_rate", pl_mhz)]:
        meta("RFSoC4x2", "xps:xsg", key, value)
    for name, direction, _, _ in REGISTERS:
        if direction:
            for key, value in [("io_dir", direction), ("io_delay", 0), ("init_val", 0), ("sample_period", 1), ("names", "reg"),
                               ("bitwidths", 32), ("bin_pts", 0), ("arith_types", 0), ("sim_port", "on"), ("show_format", "off")]:
                meta(name, "xps:sw_reg", key, value)
    meta("77777", "77777", "system", "sim_platform")
    meta("77777", "77777", "note", "simulated design, not a bitstream")
    return ("\n".join(lines) + "\n").encode("latin-1")


def config_data() -> bytes:
    """Zeros of the right length, with the sync word and the ID where a real file has them."""
    data = bytearray(BIN_BYTES)
    data[:64] = b"\xff" * 64
    data[80:84] = SYNC
    data[100:104] = WRITE_IDCODE
    data[104:108] = IDCODE_ZU48DR
    return bytes(data)


def build(clk_mhz: float = 245.76, pl_mhz: float = 122.88) -> bytes:
    head, data = header(clk_mhz, pl_mhz), config_data()
    sums = (f"?meta\t77777\t77777\tmd5_header\t{hashlib.md5(head).hexdigest()}\n"
            f"?meta\t77777\t77777\tmd5_bitstream\t{hashlib.md5(data).hexdigest()}\n?quit\n")
    return head + sums.encode() + gzip.compress(data, 6, mtime=0)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out", type=Path, nargs="?", default=Path("build/sim_platform.fpg"))
    ap.add_argument("--clk", type=float, default=245.76, help="User IP Clock Rate in the platform block, MHz")
    ap.add_argument("--pl", type=float, default=122.88, help="RFPLL PL Clock Rate in the platform block, MHz")
    args = ap.parse_args()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_bytes(build(args.clk, args.pl))
    print(f"wrote {args.out}, {args.out.stat().st_size} bytes")
