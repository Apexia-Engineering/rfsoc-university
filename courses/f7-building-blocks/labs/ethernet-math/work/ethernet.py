# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""How much of an Ethernet link is left for your data, for UDP over IPv4."""
from __future__ import annotations

PREAMBLE = 8  # preamble and start-of-frame delimiter
GAP = 12  # the idle time between frames, as bytes
HEADER = 14  # destination, source and type
FCS = 4  # the checksum at the end
IP = 20
UDP = 8
MIN_FRAME = 64  # from the header to the FCS


def wire_bytes(payload: int) -> int:
    """Byte times that one UDP packet occupies on the link, from its preamble to the end of its gap."""
    # Your code. This version forgets most of the overhead, and the smallest frame Ethernet allows.
    return HEADER + payload


def goodput(payload: int, line_gbps: float = 100.0) -> float:
    """The most UDP payload the link can carry, in Gb/s, with packets sent back to back."""
    return line_gbps * payload / wire_bytes(payload)


def packets_per_second(payload: int, line_gbps: float = 100.0) -> float:
    return line_gbps * 1e9 / (8 * wire_bytes(payload))


def fits(msps: float, bits_per_sample: int, payload: int, line_gbps: float = 100.0) -> bool:
    """Can one complex stream of `msps` million I/Q samples a second, `bits_per_sample` for I and
    for Q each, cross the link without loss?"""
    # Your code. This version compares with the line rate instead of with the goodput.
    return msps * 1e6 * 2 * bits_per_sample <= line_gbps * 1e9
