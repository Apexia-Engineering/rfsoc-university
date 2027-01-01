#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""What a bare-metal program will find, read from the hardware export before Vitis is opened. 130 module 1.

    python3 xsa_check.py design.xsa

Course 120's xsa_info.py says what is in the archive and when it was built. This one asks the questions
that a first program trips over: which serial port, which clocks really came out, which timers and
interrupts are switched on, and what answers in the PL.
"""
from __future__ import annotations

import argparse
import sys
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass
from pathlib import Path

PS = "zynq_ultra_ps_e"
# what software calls it: (the clock's setting in the block design, the switch that turns it on)
CLOCKS = {
    "A53 cores": ("CRF_APB__ACPU_CTRL", None),
    "R5F cores": ("CRL_APB__CPU_R5_CTRL", None),
    "processor's timer": ("CRL_APB__TIMESTAMP_REF_CTRL", None),
    "triple timers (pclk)": ("CRL_APB__LPD_LSBUS_CTRL", None),
    "UART0": ("CRL_APB__UART0_REF_CTRL", "UART0__PERIPHERAL__ENABLE"),
    "UART1": ("CRL_APB__UART1_REF_CTRL", "UART1__PERIPHERAL__ENABLE"),
    "pl_clk0": ("CRL_APB__PL0_REF_CTRL", "FPGA_PL0_ENABLE"),
    "pl_clk1": ("CRL_APB__PL1_REF_CTRL", "FPGA_PL1_ENABLE"),
}


@dataclass
class Design:
    files: list[str]
    ps: dict[str, str]                     # settings of the processing system, without the PSU__ in front
    blocks: list[tuple[int, int, str]]     # first address, last address, name

    def on(self, key: str) -> bool:
        return self.ps.get(key, "0") == "1"


def read(path: Path) -> Design:
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        hwh = next((n for n in names if n.endswith(".hwh")), None)
        if not hwh:
            sys.exit(f"{path.name} has no .hwh in it, so there is no block design to read")
        root = ET.fromstring(z.read(hwh))
    for m in root.iter("MODULE"):
        if m.get("MODTYPE") == PS:
            ps = {p.get("NAME", "").removeprefix("PSU__"): p.get("VALUE", "") for p in m.iter("PARAMETER")}
            blocks = sorted({(int(r.get("BASEVALUE"), 16), int(r.get("HIGHVALUE"), 16), r.get("INSTANCE", "?"))
                             for r in m.iter("MEMRANGE")})
            return Design(names, ps, blocks)
    sys.exit(f"{path.name} has no {PS} in it: this is not a Zynq UltraScale+ design")


def clocks(d: Design) -> list[tuple[str, float, float]]:
    """(name, MHz asked, MHz that came out) for the clocks that are in use."""
    out = []
    for name, (key, switch) in CLOCKS.items():
        if switch is None or d.on(switch):
            try:
                out.append((name, float(d.ps[f"{key}__FREQMHZ"]), float(d.ps[f"{key}__ACT_FREQMHZ"])))
            except (KeyError, ValueError):
                pass   # this design does not say
    return out


def describe(d: Design) -> list[str]:
    out = []
    bit = next((f for f in d.files if f.endswith(".bit")), None)
    out.append(f"ok     bitstream: {bit}" if bit else "STOP   no bitstream: the first access to the PL will find nothing there")
    if "psu_init.c" in d.files:
        out.append("ok     psu_init is there, so Vitis can build the first stage boot loader")
    else:
        out.append("STOP   no psu_init: nothing can set up the clocks and the DDR")

    uarts = [n for n in (0, 1) if d.on(f"UART{n}__PERIPHERAL__ENABLE")]
    for n in uarts:
        pins = d.ps.get(f"UART{n}__PERIPHERAL__IO", "?")
        out.append(f"{'ok    ' if n == 0 else 'look  '} console: UART{n} on {pins}. standalone_stdout has to be psu_uart_{n}")
    if not uarts:
        out.append("STOP   no UART is switched on: a program can run, and you will see nothing")

    for name, asked, actual in clocks(d):
        wrong = abs(actual / asked - 1) > 1e-3 if asked else True
        note = f"   x {actual / asked:.3f}" if wrong and asked else ""
        out.append(f"{'look  ' if wrong else 'ok    '} {name}: asked for {asked:g} MHz, got {actual:g} MHz{note}")

    timers = [n for n in range(4) if d.on(f"TTC{n}__PERIPHERAL__ENABLE")]
    out.append(f"ok     triple timers: {', '.join(f'TTC{n}' for n in timers)}" if timers
               else "look   no triple timer is switched on: there is no timer interrupt to program")
    lines = [n for n in (0, 1) if d.on(f"USE__IRQ{n}")]
    out.append(f"ok     interrupts from the PL: group {', '.join(map(str, lines))}" if lines
               else "look   no interrupt from the PL can reach the processor")

    pl = [b for b in d.blocks if b[0] < 0xC0000000 or b[0] >= 0x400000000]
    out.append(f"ok     {len(pl)} blocks answer in the PL" if pl else "look   nothing in the PL has an address")
    out += [f"         0x{first:010X}  {(last - first + 1) // 1024:6d} KiB  {name}" for first, last, name in pl]
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("xsa", type=Path)
    a = ap.parse_args()
    if not a.xsa.is_file():
        sys.exit(f"no such file: {a.xsa}")
    print(f"{a.xsa.name}")
    print("\n".join(describe(read(a.xsa))))
