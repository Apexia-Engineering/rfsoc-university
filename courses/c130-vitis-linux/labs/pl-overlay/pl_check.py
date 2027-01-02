#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Compare the PL part of a compiled device tree with the hardware design it describes.

    python3 pl_check.py build/board.dtb design.json
    python3 pl_check.py --node "pl_ps_irq0[3]" 0xA0040000 256K        what to write for a new block

On a running board, `dtc -I fs -O dtb -o live.dtb /proc/device-tree` makes the same kind of file
from the tree the kernel is using, overlays included.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

LABS_S3 = Path(__file__).resolve().parents[3] / "s3-petalinux-yocto" / "labs"
sys.path.insert(0, str(LABS_S3))
import fdt  # noqa: E402

# First GIC interrupt ID of each PL group: AMD UG1085, GIC interrupt table.
PL_GROUPS = {"pl_ps_irq0": 121, "pl_ps_irq1": 136}
SPI_BASE = 32                           # a device tree counts shared interrupts from ID 32
SENSE = {"rising edge": 1, "level high": 4}
SENSE_NAME = {1: "rising edge", 2: "falling edge", 4: "level high", 8: "level low"}
# Which compatible strings each driver claims. From the drivers' source. generic-uio is claimed
# only if the module is loaded with of_id=generic-uio.
CLAIMS = {
    "uio_pdrv_genirq": {"generic-uio"},
    "xilinx-vdma": {"xlnx,axi-dma-1.00.a", "xlnx,axi-vdma-1.00.a", "xlnx,axi-cdma-1.00.a", "xlnx,axi-mcdma-1.00.a"},
    "gpio-xilinx": {"xlnx,xps-gpio-1.00.a"},
}


def size(text: str) -> int:
    n, unit = re.fullmatch(r"(\d+)([KM])", text).groups()
    return int(n) << {"K": 10, "M": 20}[unit]


def spi(pin: str) -> int:
    """pl_ps_irq0[2] -> the number to write in the device tree."""
    group, bit = re.fullmatch(r"(pl_ps_irq[01])\[([0-7])\]", pin).groups()
    return PL_GROUPS[group] + int(bit) - SPI_BASE


def reg64(node: fdt.Node) -> list[tuple[int, int]]:
    """reg as (address, size) pairs, for a bus with two address and two size cells."""
    c = node.cells("reg")
    return [(c[i] << 32 | c[i + 1], c[i + 2] << 32 | c[i + 3]) for i in range(0, len(c) - 3, 4)]


def interrupts(node: fdt.Node) -> list[tuple[int, int, int]]:
    """(type, number, sense) of the node and of its channels, such as a DMA's."""
    out = []
    for n in node.walk():
        c = n.cells("interrupts")
        out += [tuple(c[i:i + 3]) for i in range(0, len(c) - 2, 3)]
    return out


def judge(block: dict, nodes: list[fdt.Node]) -> list[str]:
    name, base, span = block["name"], int(block["address"], 0), size(block["range"])
    here = [n for n in nodes if any(a == base for a, _ in reg64(n))]
    if not here:
        near = [n for n in nodes if n.name.endswith(f"@{base:x}")]
        if near:
            a = reg64(near[0])[0][0] if reg64(near[0]) else 0
            return [f"{name}: the node is named for 0x{base:X}, and reg says 0x{a:X}. The driver will use reg: "
                    "another block's registers, or an address where nothing answers."]
        return [f"{name}: no node at 0x{base:X}. Linux does not know that the block exists."]
    node, bad = here[0], []
    if node.props.get("status", b"okay\0") not in (b"okay\0", b"ok\0"):
        bad.append(f"{name}: status is \"{node.text('status')}\". No device is created, no driver is asked, and no "
                   "line is printed.")
    want = CLAIMS[block["driver"]]
    if not want & set(node.strings("compatible")):
        bad.append(f"{name}: no driver claims {', '.join(node.strings('compatible'))}. The device appears under "
                   f"/sys/bus/platform/devices without a driver. Expected {' or '.join(sorted(want))}.")
    got = reg64(node)[0][1]
    if got < span:
        bad.append(f"{name}: reg covers 0x{got:X} bytes of 0x{span:X}. Registers near the base work, and mapping or "
                   "reading anything beyond fails.")
    if got > span:
        bad.append(f"{name}: reg covers 0x{got:X} bytes, more than the block's 0x{span:X}. It overlaps what comes next.")
    irqs = interrupts(node)
    if block["interrupt"]:
        number, sense = spi(block["interrupt"]), SENSE[block["sense"]]
        if not irqs:
            bad.append(f"{name}: no interrupts property. The driver has to poll, or refuses to start.")
        for kind, n, s in irqs:
            if kind != 0:
                bad.append(f"{name}: interrupt type {kind}. PL interrupts are shared ones, type 0.")
            if n == number + SPI_BASE:
                bad.append(f"{name}: interrupt {n} is the GIC's own ID for {block['interrupt']}. The device tree counts "
                           f"from 32, so write {number}. As it stands the kernel listens to ID {n + SPI_BASE}: the driver "
                           "starts without a complaint and waits for ever.")
            elif n != number:
                bad.append(f"{name}: interrupt {n}, and {block['interrupt']} is {number}.")
            if s != sense:
                bad.append(f"{name}: asks for {SENSE_NAME.get(s, s)}, and the block drives {block['sense']}. If the line "
                           "is already high when the handler ends, no new edge comes, and the next interrupt is lost.")
    return bad


def check(root: fdt.Node, design: dict) -> list[str]:
    bus = root.find("/pl-bus")
    nodes = [n for n in bus.children.values() if "reg" in n.props]
    return [line for b in design["blocks"] for line in judge(b, nodes)]


def snippet(pin: str | None, address: int, span: int) -> str:
    lines = [f"reg = <0x{address >> 32:x} 0x{address & 0xFFFFFFFF:x} 0x{span >> 32:x} 0x{span & 0xFFFFFFFF:x}>;"]
    if pin:
        lines += ["interrupt-parent = <&gic>;", f"interrupts = <0 {spi(pin)} 4>;      // {pin}, GIC ID {spi(pin) + 32}, level high"]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("files", nargs="*", help="a .dtb and the design's .json")
    ap.add_argument("--node", nargs=3, metavar=("PIN", "ADDRESS", "RANGE"), help="print reg and interrupts for a block")
    args = ap.parse_args(argv)
    if args.node:
        print(snippet(args.node[0], int(args.node[1], 0), size(args.node[2])))
        return 0
    if len(args.files) != 2:
        ap.error("name a .dtb and a .json")
    design = json.loads(Path(args.files[1]).read_text(encoding="utf-8"))
    bad = check(fdt.parse(Path(args.files[0]).read_bytes()), design)
    for line in bad:
        print(f"PROBLEM  {line}")
    print("FAIL" if bad else f"PASS: {len(design['blocks'])} blocks: address, size, interrupt and driver agree with the design")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
