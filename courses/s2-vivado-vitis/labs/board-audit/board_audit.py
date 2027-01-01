# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Open a Vivado board file and say what it will make the tools believe.

    python3 board_audit.py board_files/rfsoc4x2/1.0/board.xml
    python3 board_audit.py .../board.xml --silicon XCZU48DR-2FFVG1517E     compare with the chip
    python3 board_audit.py .../board.xml --pins                            list every pin it defines

The board_part string it prints is what Tcl wants:  set_property board_part <string> [current_project]
"""
from __future__ import annotations

import argparse
import re
import sys
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Part:
    device: str  # xczu48dr
    package: str  # ffvg1517
    speed: str  # 1, 2, l1, l2 or 2l
    temp: str  # e or i

    def __str__(self) -> str:
        return f"{self.device}-{self.package}-{self.speed}-{self.temp}"


def parse_vivado_part(text: str) -> Part:
    """Vivado writes xczu48dr-ffvg1517-2-e."""
    m = re.fullmatch(r"(xc\w+)-([a-z]{4}\d+)-(\w+)-([a-z])", text.lower())
    if not m:
        raise ValueError(f"not a Vivado UltraScale+ part name: {text}")
    return Part(*m.groups())


def parse_silicon(text: str) -> Part:
    """The chip, the data sheet and the parts list write XCZU48DR-2FFVG1517E."""
    m = re.fullmatch(r"(xc\w+)-(l?\d)([a-z]{4}\d+)([a-z])", text.lower())
    if not m:
        raise ValueError(f"not an ordering code: {text}")
    device, speed, package, temp = m.groups()
    return Part(device, package, speed, temp)


@dataclass
class Board:
    vendor: str
    name: str
    version: str
    part: Part
    interfaces: list[str]
    pins: list[tuple[str, str, str]]  # name, location, I/O standard

    @property
    def board_part(self) -> str:
        return f"{self.vendor}:{self.name}:part0:{self.version}"


def read_board(path: Path) -> Board:
    root = ET.parse(path).getroot()
    fpga = next(c for c in root.iter("component") if c.get("type") == "fpga")
    pin_file = path.with_name(fpga.get("pin_map_file", "part0_pins.xml"))
    pins = []
    if pin_file.exists():
        for p in ET.parse(pin_file).getroot().iter("pin"):
            pins.append((p.get("name", ""), p.get("loc", ""), p.get("iostandard", "")))
    version = root.findtext("file_version", "?").strip()
    interfaces = [i.get("name", "") for i in root.iter("interface") if i.get("of_component")]
    return Board(root.get("vendor", "?"), root.get("name", "?"), version, parse_vivado_part(fpga.get("part_name", "")), interfaces, pins)


def compare(board: Part, silicon: Part) -> list[str]:
    """Differences, most serious first. An empty list means they agree."""
    out = []
    if board.device != silicon.device:
        out.append(f"DIFFERENT DEVICE: the board file says {board.device}, the chip is {silicon.device}. A bitstream will not load.")
    if board.package != silicon.package:
        # AMD: packages with the same last letter and number (G1517) have one footprint and one pinout.
        same_pinout = re.search(r"[a-z]\d+$", board.package)[0] == re.search(r"[a-z]\d+$", silicon.package)[0]
        out.append(f"DIFFERENT PACKAGE: {board.package} against {silicon.package}. " + (
            "They share one pinout, so no tool will complain. Is this the file of another board?"
            if same_pinout else "Pin names will not match."))
    if board.speed != silicon.speed:
        out.append(
            f"DIFFERENT SPEED GRADE: the board file says -{board.speed}, the chip is -{silicon.speed}. "
            f"The bitstream loads, but timing was checked for another chip. Build for {silicon} instead."
        )
    if board.temp != silicon.temp:
        out.append(f"DIFFERENT TEMPERATURE GRADE: -{board.temp} against -{silicon.temp}.")
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("board_xml", type=Path)
    ap.add_argument("--silicon", help="the ordering code of the chip on your board")
    ap.add_argument("--pins", action="store_true", help="list the pins")
    args = ap.parse_args()
    path = args.board_xml / "board.xml" if args.board_xml.is_dir() else args.board_xml
    if not path.is_file():
        print(f"PROBLEM: no board.xml at {path}")
        return 1
    b = read_board(path)
    print(f"board_part  {b.board_part}")
    print(f"part        {b.part}")
    print(f"interfaces  {', '.join(b.interfaces) or 'none'}")
    print(f"pins        {len(b.pins)}")
    if args.pins:
        for name, loc, std in b.pins:
            print(f"  {loc:<6} {std:<12} {name}")
    if args.silicon:
        diffs = compare(b.part, parse_silicon(args.silicon))
        print("\n".join(diffs) if diffs else "the board file and the chip agree")
        return 1 if diffs else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
