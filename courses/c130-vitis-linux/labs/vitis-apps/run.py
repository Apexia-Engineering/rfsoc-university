# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Load the bitstream and a program into the RFSoC 4x2 over JTAG, and start it.

    vitis -s run.py hello --bit .../gpio_blinky_top.bit
    vitis -s run.py hello --bit ... --server lab-pc:3121     the board hangs on another computer

The order matters, and it is the one in AMD's UG1400: reset the chip, load the PL, let the FSBL set up
clocks and DDR, and only then download the program into that DDR. Set the board's boot switch to JTAG
first, and open the serial console before you start.
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent


def find(work: Path, name: str) -> Path:
    found = sorted(work.glob(f"**/{name}"))
    if not found:
        sys.exit(f"no {name} under {work}. Build first: vitis -s build.py {work.name} --xsa ...")
    return found[0]


def run(program: str, bit: Path, server: str) -> None:
    import xsdb

    work = HERE / "build" / program
    elf, fsbl = find(work, f"{program}.elf"), find(work, "fsbl.elf")
    if not bit.is_file():
        sys.exit(f"no such file: {bit}")
    s = xsdb.start_debug_session()
    s.connect(url=f"TCP:{server}")
    s.targets("--set", filter="name =~ PSU")
    s.rst(type="system")
    s.fpga(file=str(bit))
    s.targets("--set", filter="name =~ *Cortex-A53 #0*")
    s.rst(type="cores")
    s.dow(str(fsbl))
    s.con()
    time.sleep(3)          # the FSBL trains the DDR. Without it the next line has nowhere to write to
    s.stop()
    s.dow(str(elf))
    s.con()
    print("running. Look at the serial console")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("program")
    ap.add_argument("--bit", type=Path, required=True)
    ap.add_argument("--server", default="localhost:3121")
    a = ap.parse_args()
    run(a.program, a.bit, a.server)
