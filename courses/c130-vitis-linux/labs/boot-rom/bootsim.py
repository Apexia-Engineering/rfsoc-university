#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""What would a Zynq UltraScale+ chip do with this SD card?

    python3 bootsim.py /media/$USER/BOOT
    python3 bootsim.py /media/$USER/BOOT --multiboot 1      after a soft reset with that value

Follows the boot ROM and the FSBL through the files on the card: which one is tried, why it is
turned down, and what the serial port shows. The rules are from AMD UG1085 (golden image search,
error codes) and from the FSBL's source. It reads headers and lengths. It cannot know whether the
programs inside work.
"""
from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass, field
from pathlib import Path

import bootimg

LAST_FILE = 8191                        # UG1137: how many files the search goes through
BANNER = {"fsbl": "Zynq MP First Stage Boot Loader", "bl31": "NOTICE:  BL31: ...", "u-boot": "U-Boot 20.."}


@dataclass
class Result:
    ends: str                           # "boots", "silent" or "stuck"
    file: str | None = None             # the file whose FSBL ran last
    multiboot: int = 0                  # CSU_MULTI_BOOT at the end
    errors: tuple[int, int] = (0, 0)    # CSU_BR_ERROR: first and latest error of the boot ROM
    log: list[str] = field(default_factory=list)


def file_name(multiboot: int) -> str:
    """xfsbl_misc.c, XFsbl_MakeSdFileName. The boot ROM uses the same names."""
    return "BOOT.BIN" if multiboot == 0 else f"BOOT{multiboot:04d}.BIN"


def boot(files: dict[str, bytes], multiboot: int = 0) -> Result:
    """files: what is in the first partition. FAT does not care about upper and lower case."""
    card = {k.upper(): v for k, v in files.items()}
    r, first = Result("silent", multiboot=multiboot), 0
    last = max([int(k[4:8]) for k in card if len(k) == 12 and k.startswith("BOOT") and k.endswith(".BIN") and k[4:8].isdigit()] + [0])
    while r.multiboot <= last:
        name = file_name(r.multiboot)
        b = card.get(name)
        error = bootimg.rom_error(b) if b is not None else 0
        if b is None or error:
            r.log.append(f"boot ROM   {name}: " + ("not on the card" if b is None else f"turned down, error 0x{error:02X}"))
            first = first or error
            r.errors = (first, error)
            r.multiboot += 1
            continue
        r.log.append(f"boot ROM   {name}: header accepted, FSBL loaded")
        r.file, said = name, [BANNER["fsbl"]]
        fault = None
        for n, p in enumerate(bootimg.partitions(b)):
            if n == 0:
                continue
            if not p.header_ok:
                fault = (n, 0x4017)
            elif p.sha and p.start + p.size > len(b):
                fault = (n, 0x404F)
            if fault:
                break
            if p.start + p.size > len(b):
                # The FSBL asks for p.size bytes, gets fewer, and does not compare the two.
                r.log.append(f"FSBL       partition {n} ({p.name}) ends {p.start + p.size - len(b)} bytes behind the end of the "
                             "file. The FSBL does not notice")
                r.log += [f"console    {s}" for s in said] + [
                    f"console    (from here, part of {p.name} is whatever was in memory before)"]
                r.ends = "stuck"
                return r
            said += [text for key, text in BANNER.items() if p.name.startswith(key) and text not in said]
        r.log.append(f"console    {said[0]}")
        if fault:
            r.log.append(f"FSBL       partition {fault[0]}: error 0x{fault[1]:04X}. Adds 1 to CSU_MULTI_BOOT and resets")
            r.multiboot += 1
            continue
        r.log += [f"console    {s}" for s in said[1:]]
        r.ends = "boots"
        return r
    r.errors = (first or 0x4B, 0x4B)
    r.log.append(f"boot ROM   nothing up to BOOT{LAST_FILE}.BIN. Stops, and says so only in CSU_BR_ERROR")
    return r


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("card", type=Path, help="the card's first partition, or a folder with its files")
    ap.add_argument("--multiboot", type=int, default=0)
    a = ap.parse_args()
    files = {p.name: p.read_bytes() for p in a.card.iterdir() if p.is_file() and p.suffix.upper() == ".BIN"}
    r = boot(files, a.multiboot)
    print("\n".join(r.log))
    print({"boots": f"=> reaches U-Boot, from {r.file}", "stuck": f"=> starts {r.file}, which is not complete. No fallback",
           "silent": "=> nothing on the serial port"}[r.ends]
          + (f". CSU_MULTI_BOOT is {r.multiboot}" if r.multiboot and r.ends != "silent" else "")
          + (f". CSU_BR_ERROR 0x{r.errors[0]:02X}{r.errors[1]:02X}" if r.ends == "silent" else ""))
    return 0 if r.ends == "boots" else 1


if __name__ == "__main__":
    sys.exit(main())
