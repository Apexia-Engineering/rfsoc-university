# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Find the first broken layer between a block in the PL and the program that uses it."""
from __future__ import annotations

from board import Board, Want

STORM = 100_000                     # interrupts per second that no block of ours can mean


def diagnose(b: Board, want: Want, later: Board | None = None, seconds: float = 1.0) -> tuple[str, str]:
    """(layer, what to do about it). `later` is the same board `seconds` later, while it works."""
    if b.fpga_state() != "operating":
        return "pl", f"the FPGA manager says {b.fpga_state()!r}. Load the bitstream, and touch no PL address before"
    node = b.node(want.address)
    if node is None:
        return "node", f"no node @{want.address:x} in /proc/device-tree. The overlay or the new .dtb was not loaded"
    if node["status"] not in ("okay", "ok"):
        return "status", f"{node['name']} has status {node['status']!r}"
    device = b.device(want.address)
    if device is None:
        return "device", "the node made no platform device. Is its parent a simple-bus, and is the unit address right?"
    if b.driver(device) is None:
        why = b.waiting(device)
        if why:
            return "deferred", f"the driver is waiting: {why}"
        if not b.driver_loaded(want.driver):
            return "driver", f"{want.driver} is not in this kernel, or not loaded"
        return "driver", f"{want.driver} is loaded and does not claim {', '.join(node['compatible'])}"
    size = b.map_size(device)
    if size is not None and size < want.size:
        return "window", f"UIO maps 0x{size:x} bytes of 0x{want.size:x}. Correct reg in the device tree"
    irq = b.irq(device)
    if irq is None:
        return "interrupt", "no line in /proc/interrupts. The node has no interrupts property, or nobody opened the device yet"
    if irq.gic_id != want.spi + 32:
        off = " The device tree wants the GIC's number minus 32." if irq.gic_id == want.spi + 64 else ""
        return "interrupt", f"listens to GIC {irq.gic_id}, and the block drives {want.spi + 32}.{off}"
    if later is not None:
        again = later.irq(device)
        rate = ((again.count if again else 0) - irq.count) / seconds
        if rate <= 0:
            return "silent", "the number is right and no interrupt comes. Look at the block: is it clocked, and was it started?"
        if rate > STORM:
            return "storm", f"{rate:.0f} interrupts a second. The handler does not clear or mask the cause"
    return "ok", "every layer that Linux can see is fine. Read the ID register next"
