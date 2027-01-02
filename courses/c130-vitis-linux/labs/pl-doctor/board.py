# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""What Linux knows about one block in the PL, read from the files that it keeps anyway.

Nothing here touches the block itself. Every path is under `root`, which is / on a board and a
made-up folder in the tests.
"""
from __future__ import annotations

import re
import struct
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Want:
    """The block as the hardware design has it."""
    address: int
    size: int
    spi: int                        # the number in the device tree: GIC ID minus 32
    driver: str


@dataclass(frozen=True)
class Irq:
    gic_id: int
    count: int


class Board:
    def __init__(self, root: str | Path = "/"):
        self.root = Path(root)

    def _text(self, path: str) -> str | None:
        try:
            return (self.root / path).read_text(encoding="utf-8", errors="replace").strip("\0\n ")
        except OSError:
            return None

    def fpga_state(self) -> str | None:
        """'operating' once a bitstream is loaded, whoever loaded it. None: no FPGA manager."""
        return self._text("sys/class/fpga_manager/fpga0/state")

    def node(self, address: int) -> dict | None:
        """The device tree node for an address, from the tree that the kernel is using now."""
        for p in sorted((self.root / "proc/device-tree").rglob(f"*@{address:x}")):
            reg = (p / "reg").read_bytes() if (p / "reg").exists() else b""
            return {"name": p.name, "compatible": (self._text(str(p.relative_to(self.root) / "compatible")) or "").split("\0"),
                    "status": self._text(str(p.relative_to(self.root) / "status")) or "okay", "reg": struct.unpack(f">{len(reg) // 4}I", reg)}
        return None

    def device(self, address: int) -> Path | None:
        """Linux makes a platform device for each enabled node on a simple-bus: a0000000.spectrum"""
        return next(iter(sorted((self.root / "sys/bus/platform/devices").glob(f"{address:x}.*"))), None)

    def driver(self, device: Path) -> str | None:
        link = device / "driver"
        return link.resolve().name if link.exists() else None

    def driver_loaded(self, name: str) -> bool:
        return (self.root / "sys/bus/platform/drivers" / name).exists()

    def map_size(self, device: Path) -> int | None:
        """The size of a UIO device's first mapping. None if the driver is not UIO."""
        for m in sorted(device.glob("uio/uio*/maps/map0/size")):
            return int(m.read_text(), 0)
        return None

    def irq(self, device: Path) -> Irq | None:
        """The line of /proc/interrupts that ends in this device's name. UIO uses the node's name."""
        address, _, name = device.name.partition(".")
        for line in (self._text("proc/interrupts") or "").splitlines():
            f = line.split()
            if f and f[-1] in (device.name, name, f"{name}@{address}"):
                counts = [int(x) for x in f[1:] if x.isdigit()]
                chip = next(i for i, x in enumerate(f) if x.startswith("GIC"))
                return Irq(int(f[chip + 1]), sum(counts[:chip - 1]))
        return None

    def waiting(self, device: Path) -> str | None:
        """Why a driver put this device off, if it did. Needs debugfs, and root."""
        for line in (self._text("sys/kernel/debug/devices_deferred") or "").splitlines():
            if re.match(re.escape(device.name) + r"\b", line):
                return line.partition("\t")[2] or "no reason given"
        return None
