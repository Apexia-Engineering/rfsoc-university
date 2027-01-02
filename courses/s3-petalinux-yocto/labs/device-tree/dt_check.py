#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Say what an RFSoC 4x2 would do with a device tree, before you boot it.

    python3 dt_check.py build/board.dtb

It reads the compiled .dtb, so it sees what the kernel sees, after every override.
The board facts: 4 GB of PS DDR in two 2 GB banks, the serial console on PS UART1, and the
Ethernet PHY at MDIO address 15, from Real Digital's BSP and the RFSoC-PYNQ board files.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import fdt  # noqa: E402

GIB = 1 << 30
DDR_BYTES = 4 * GIB
PHY_ADDRESS = 0xF


def memory_bytes(root: fdt.Node) -> int:
    total = 0
    for n in root.children.values():
        if n.text("device_type") == "memory":
            c = n.cells("reg")
            for i in range(0, len(c) - 3, 4):
                total += (c[i + 2] << 32) | c[i + 3]
    return total


def check(root: fdt.Node) -> list[str]:
    """What goes wrong on the board, one sentence each. An empty list is a pass."""
    bad = []
    mem = memory_bytes(root)
    if mem > DDR_BYTES:
        bad.append(f"Linux is told it has {mem / GIB:g} GB of memory and the board has 4. It crashes, or "
                   "corrupts data, the first time it uses an address with no memory behind it.")
    elif mem < DDR_BYTES - (64 << 20):
        bad.append(f"Linux is told it has {mem / GIB:g} GB, so part of the board's 4 GB is never used.")

    args = root.find("/chosen").text("bootargs").split() if root.find("/chosen") else []
    consoles = [a.split("=", 1)[1] for a in args if a.startswith("console=")]
    if not consoles or not consoles[-1].startswith("ttyPS0"):
        bad.append("The serial port shows kernel messages, then init's messages go somewhere else: init "
                   f"uses /dev/console, and the last console= is {consoles[-1] if consoles else 'missing'}.")

    gem = root.find("/axi/ethernet@ff0c0000")
    phy = fdt.by_phandle(root, (gem.cells("phy-handle") or [0])[0])
    if gem.text("status") not in ("okay", "ok") or phy is None:
        bad.append("No Ethernet: the port is disabled, or has no PHY.")
    elif phy.cells("reg") != [PHY_ADDRESS]:
        bad.append(f"No Ethernet link: nothing answers at PHY address {phy.cells('reg')[0]}.")

    for bus in root.children.values():
        if "ranges" not in bus.props:
            continue
        want = bus.cells("#address-cells")[0] + bus.cells("#size-cells")[0]
        for n in bus.children.values():
            cells = n.cells("reg")
            if len(cells) % want:
                bad.append(f"The driver for {n.name} never finds its registers: reg has {len(cells)} "
                           f"cells and this bus needs groups of {want}.")
    return bad


if __name__ == "__main__":
    tree = fdt.parse(Path(sys.argv[1]).read_bytes())
    problems = check(tree)
    for p in problems:
        print(f"PROBLEM  {p}")
    print("FAIL" if problems else f"PASS: {memory_bytes(tree) / GIB:g} GB, console, Ethernet and PL nodes agree with the board")
    sys.exit(bool(problems))
