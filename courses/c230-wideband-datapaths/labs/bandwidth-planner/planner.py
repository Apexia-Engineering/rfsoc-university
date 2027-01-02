#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Say whether a stream of samples fits the board's memory, its Ethernet and the host behind it.

    python3 planner.py --board rfsoc4x2 --streams 1                       one ADC, 4915.2 MSPS, 16-bit
    python3 planner.py --board zcu208 --streams 2 --bits 12               two ADCs packed to 12 bits
    python3 planner.py --board zcu216 --fs 2457.6 --complex --streams 2   I/Q after decimation
    python3 planner.py --board rfsoc4x2 --streams 1 --payload 1408        small packets

Only arithmetic. The numbers it starts from are in BOARDS, with their sources. 230 modules 4 and 5.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass


@dataclass(frozen=True)
class Board:
    name: str
    controllers: int            # separate PL DDR4 interfaces
    bus_bits: int               # data width of each
    mts: float                  # MT/s
    gbytes: float               # capacity of each, GB = 2^30 bytes
    x16: bool                   # x16 parts have two bank groups, x8 parts four (PG150)
    source: str


BOARDS = {
    "rfsoc4x2": Board("RFSoC 4x2", 1, 64, 2400, 4, True, "Real Digital RFSoC 4x2 Reference Manual A6"),
    "zcu208": Board("ZCU208", 2, 32, 2666.67, 4, False, "AMD UG1410, AMD DS926 (-2 speed grade)"),
    "zcu216": Board("ZCU216", 2, 32, 2666.67, 4, False, "AMD UG1390, AMD DS926 (-2 speed grade)"),
}
WRITE_EFFICIENCY = 0.89         # PG150, sequential write, DDR4 x8. Random traffic: 0.24
URAM_BYTES = 80 * 36864         # 80 blocks of 288 Kb on the XCZU48DR and XCZU49DR
LINE_GBPS = 100.0
FRAME_EXTRA = 8 + 4 + 12        # preamble and SFD, FCS, gap
NET_HEADERS = 14 + 20 + 8       # Ethernet, IPv4, UDP


def sample_rate_gbps(msps: float, bits: int, is_complex: bool, streams: int) -> float:
    return msps * 1e6 * bits * (2 if is_complex else 1) * streams / 1e9


def ddr(board: Board) -> dict[str, float]:
    raw = board.bus_bits * board.mts * 1e6 / 1e9
    return {"raw_each": raw, "practical_each": raw * WRITE_EFFICIENCY,
            "raw": raw * board.controllers, "practical": raw * WRITE_EFFICIENCY * board.controllers,
            "bytes": board.gbytes * 2**30 * board.controllers}


def ethernet(payload: int, app_header: int = 22) -> dict[str, float]:
    """`payload` is sample bytes in a packet. Rates are in Gb/s of samples."""
    on_wire = payload + app_header + NET_HEADERS + FRAME_EXTRA
    return {"frame": on_wire - FRAME_EXTRA, "wire": on_wire, "efficiency": payload / on_wire,
            "max_gbps": LINE_GBPS * payload / on_wire, "mtu": payload + app_header + 28}


def verdict(need: float, practical: float, raw: float) -> str:
    if need > raw:
        return "DOES NOT FIT: more than the bus can carry at 100 % efficiency"
    if need > practical:
        return "DOES NOT FIT in practice: it would need more than 89 % efficiency"
    if need > 0.9 * practical:
        return "TIGHT: under 10 % margin; any second user of this memory breaks it"
    return "fits"


def report(board: Board, msps: float, bits: int, is_complex: bool, streams: int, payload: int) -> list[str]:
    need = sample_rate_gbps(msps, bits, is_complex, streams)
    d, e = ddr(board), ethernet(payload)
    kind = "I/Q" if is_complex else "real"
    out = [f"{board.name}: {streams} x {msps:g} MSPS {kind}, {bits} bits",
           f"  samples    {need:8.2f} Gb/s = {need / 8:.3f} GB/s", ""]
    out.append(f"  DDR4       {d['raw']:8.2f} Gb/s raw, {d['practical']:.2f} practical ({board.controllers} x {board.bus_bits} bits at {board.mts:.0f} MT/s)")
    if board.controllers > 1:
        out.append(f"             {d['raw_each']:8.2f} Gb/s raw, {d['practical_each']:.2f} practical on each interface")
        one = need / streams
        if one > d["practical_each"]:
            out.append("             one stream is too much for one interface: split it across both")
    out.append(f"             {verdict(need, d['practical'], d['raw'])}; needs {need / d['raw']:.1%} of raw")
    out.append(f"             a full memory holds {d['bytes'] * 8 / (need * 1e9) * 1e3:.0f} ms; all the UltraRAM {URAM_BYTES * 8 / (need * 1e3):.0f} us")
    out.append("")
    out.append(f"  Ethernet   {e['max_gbps']:8.2f} Gb/s of samples at most, with {payload} sample bytes in a {e['wire']}-byte slot ({e['efficiency']:.1%})")
    if e["mtu"] > 9000:
        out.append(f"             the IP packet is {e['mtu']} bytes, more than a 9000-byte MTU: most hosts will drop it")
    if need > e["max_gbps"]:
        fit = int(e["max_gbps"] / sample_rate_gbps(msps, 1, is_complex, streams))
        out.append(f"             DOES NOT FIT: {need / e['max_gbps']:.2f} x too much; {fit} bits a sample would fit")
    else:
        pps = need * 1e9 / 8 / payload
        out.append(f"             fits: {need / e['efficiency']:.2f} Gb/s on the wire, {pps / 1e6:.3f} million packets/s, one every {1e9 / pps:.0f} ns")
        out.append(f"             the host must take {need / 8:.2f} GB/s: a terabyte every {8e3 / need:.0f} s")
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--board", choices=BOARDS, default="rfsoc4x2")
    ap.add_argument("--streams", type=int, default=1)
    ap.add_argument("--fs", type=float, default=4915.2, metavar="MSPS")
    ap.add_argument("--bits", type=int, default=16, help="bits for I, and for Q")
    ap.add_argument("--complex", action="store_true")
    ap.add_argument("--payload", type=int, default=8192, help="sample bytes in a packet")
    a = ap.parse_args()
    print("\n".join(report(BOARDS[a.board], a.fs, a.bits, a.complex, a.streams, a.payload)))


if __name__ == "__main__":
    main()
