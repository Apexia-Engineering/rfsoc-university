#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Why does this overlay not work? Cheapest check first.

    python3 doctor.py spectrum.bit             the .bit and the .hwh beside it
    python3 doctor.py spectrum.bit --board     and what PYNQ made of them, and every DMA's state
    python3 doctor.py --dmasr 0x4011           one DMA status word in plain words

It reads files and status registers. The one thing it never does by itself is read a register on a
converter clock: with the clock off, that read does not return.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from xml.etree import ElementTree

LABS = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(LABS / "hwh"), str(LABS / "hwh" / "solution")]
import bitinfo  # noqa: E402  module 5: do the two files belong together?
import hwh as handoff  # noqa: E402  module 5: read a .hwh the way PYNQ does

# AXI DMA status register (PG021, MM2S_DMASR and S2MM_DMASR)
HALTED, IDLE, SG = 1 << 0, 1 << 1, 1 << 3
INTERNAL, SLAVE, DECODE = 1 << 4, 1 << 5, 1 << 6


def files(bit_path: Path, hwh_path: Path | None = None) -> list[str]:
    """What is wrong with the pair on disk."""
    hwh_path = hwh_path or bit_path.with_suffix(".hwh")
    if not bit_path.exists():
        return [f"{bit_path.name} is not there"]
    if not hwh_path.exists():
        return [f"{hwh_path.name} is not there. PYNQ needs it beside the .bit, with the same name"]
    try:
        bit = bitinfo.read_bit_header(bit_path.read_bytes()[:4096])
    except (ValueError, IndexError, LookupError, bitinfo.struct.error):
        size = bit_path.stat().st_size
        return [f"{bit_path.name} ({size} bytes) is not a Vivado .bit file. A Git LFS pointer, or a failed download?"]
    return bitinfo.compare(bit, ElementTree.parse(hwh_path).getroot())


def metadata(loaded: dict, hwh_path: Path) -> list[str]:
    """`loaded` is the overlay's ip_dict. Does it agree with the .hwh that is on disk now?

    PYNQ keeps the parsed metadata under the hash of the .bit alone. Change only the .hwh and it
    still serves the old one."""
    disk = handoff.ip_dict(ElementTree.parse(hwh_path).getroot())
    have = {k: v for k, v in loaded.items() if v.get("phys_addr") is not None}
    out = []
    for name in sorted(disk.keys() - have.keys()):
        out.append(f"{name} is in the .hwh but not in the loaded overlay")
    for name in sorted(disk.keys() & have.keys()):
        if disk[name]["phys_addr"] != have[name]["phys_addr"]:
            out.append(f"{name} is at 0x{have[name]['phys_addr']:X} in the loaded overlay "
                       f"and at 0x{disk[name]['phys_addr']:X} in the .hwh")
    if out:
        out.append("PYNQ is using old metadata. Run PL.reset(), then load again (module 5)")
    return out


def dma_state(status: int, control: int = 1, length: int | None = None, asked: int | None = None) -> str:
    """One direct-mode DMA channel in plain words, and what to do next."""
    if status & INTERNAL:
        why = "the packet was longer than the buffer: TLAST is late or missing. Compare the packetizer's length with the transfer's"
    elif status & SLAVE:
        why = "the memory side answered with an error: is the buffer's address one the DMA is mapped to?"
    elif status & DECODE:
        why = "the address leads nowhere: use buf.device_address, and check the DMA's address map in Vivado"
    elif not control & 1 or status & HALTED:
        return "stopped. Call recvchannel.start() before a transfer"
    elif status & IDLE:
        if length is not None and asked is not None and length < asked:
            return f"finished early: {length} of {asked} bytes, so TLAST came before the buffer was full"
        return "idle: the last transfer finished"
    elif length == 0:
        return "ready: no transfer was asked for yet"
    else:
        return ("waiting for data or for TLAST. If data is flowing, TLAST never comes. If not, look upstream: "
                "clock, tile, start bit")
    return f"error, halted: {why}. Then reset the DMA, because stop() is not enough"


def order_of_work(found: dict[str, list[str]]) -> str:
    """The report: the first stage with a finding is the one to fix. Later ones may be its effects."""
    lines, first = [], True
    for stage, items in found.items():
        lines.append(f"{'ok  ' if not items else 'FIX ' if first else 'then'} {stage}")
        lines += [f"       {x}" for x in items]
        first = first and not items
    return "\n".join(lines)


def in_chip(bit_hash: str, state) -> list[str]:
    """`state` is PYNQ's record of the last bitstream it loaded, or None.

    Overlay(..., download=False).is_loaded() is no use here. The constructor tells the device its
    own file name first, so the answer is always True. The hash in PYNQ's record is evidence."""
    if state is None:
        return ["PYNQ has loaded nothing since power-on"]
    if state.bitfile_hash != bit_hash:
        return [f"the last bitstream loaded was {state.bitfile_name}, or an older build of this file. "
                "Driver objects made for one are stale for the other"]
    return []


def board(bit_path: Path) -> dict[str, list[str]]:
    from pynq import MMIO, Overlay
    from pynq.pl_server.global_state import (bitstream_hash, global_state_file_exists,
                                             initial_global_state_file_boot_check, load_global_state)
    initial_global_state_file_boot_check()      # PYNQ's record outlives a power cycle. This removes it if the chip is empty
    state = load_global_state() if global_state_file_exists() else None
    found = {"this bitstream is the one in the chip": in_chip(bitstream_hash(str(bit_path)), state)}
    ol = Overlay(str(bit_path), download=False)
    found["PYNQ's metadata matches the .hwh"] = metadata(ol.ip_dict, bit_path.with_suffix(".hwh"))
    if found["this bitstream is the one in the chip"]:
        return found                            # the addresses may belong to another design: do not touch them
    states = []
    for name, ip in ol.ip_dict.items():
        if "axi_dma:" in ip["type"]:
            m = MMIO(ip["phys_addr"], 0x60)
            text = dma_state(m.read(0x34), m.read(0x30), m.read(0x58))      # the receive side, S2MM
            if not text.startswith(("idle", "stopped", "ready")):
                states.append(f"{name}: {text}")
    found["no DMA is stuck"] = states
    return found


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("bit", nargs="?", type=Path)
    ap.add_argument("--board", action="store_true")
    ap.add_argument("--dmasr", type=lambda s: int(s, 0), help="decode one status word and stop")
    a = ap.parse_args(argv)
    if a.dmasr is not None:
        print(f"0x{a.dmasr:08X}  {dma_state(a.dmasr)}")
        return 0
    if a.bit is None:
        ap.error("name a .bit file")
    found = {"the .bit and the .hwh belong together": files(a.bit)}
    if a.board and not found["the .bit and the .hwh belong together"]:
        found |= board(a.bit)
    print(order_of_work(found))
    return int(any(found.values()))


if __name__ == "__main__":
    raise SystemExit(main())
