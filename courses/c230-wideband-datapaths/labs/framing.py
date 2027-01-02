# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The packet format of course 230, in Python. The packetizer RTL, the sender and the receiver share it.

One frame is one 64-byte header beat, then the samples:

    bytes  0-13   Ethernet   destination MAC, source MAC, type 0x0800        big-endian
    bytes 14-33   IPv4       20 bytes, no options, checksum filled in        big-endian
    bytes 34-41   UDP        ports, length, checksum 0 (not used)            big-endian
    bytes 42-63   stream     magic, version, flags, stream id, sequence, timestamp   little-endian
    bytes 64-     samples    16-bit I, 16-bit Q, oldest first                little-endian

`sequence` counts packets, sent or dropped. `timestamp` is the number of the packet's first sample.
"""
from __future__ import annotations

import ipaddress
import struct
from typing import NamedTuple

MAGIC = 0x5346
VERSION = 1
FLAG_GAP = 0x01                         # packets were dropped just before this one
STREAM = struct.Struct("<HBBHQQ")       # 22 bytes, so the whole header is 64
SAMPLES_BYTES = 8192
HEADER_BYTES = 64
WIRE_EXTRA = 8 + 4 + 12                 # preamble and SFD, FCS, shortest gap


class Header(NamedTuple):
    magic: int
    version: int
    flags: int
    stream: int
    sequence: int
    timestamp: int


def stream_header(sequence: int, timestamp: int, stream: int = 0, flags: int = 0) -> bytes:
    return STREAM.pack(MAGIC, VERSION, flags, stream, sequence, timestamp)


def parse(payload: bytes | memoryview) -> Header:
    """Read the stream header at the start of a UDP payload."""
    h = Header(*STREAM.unpack_from(payload))
    if h.magic != MAGIC or h.version != VERSION:
        raise ValueError(f"not our packet: magic {h.magic:#06x}, version {h.version}")
    return h


def ip_checksum(header: bytes) -> int:
    """One's complement sum of 16-bit words. Over a header with a right checksum it returns 0."""
    s = sum(struct.unpack(f">{len(header) // 2}H", header))
    while s >> 16:
        s = (s & 0xFFFF) + (s >> 16)
    return s ^ 0xFFFF


def frame(samples: bytes, sequence: int, timestamp: int, *, dst_mac: int, src_mac: int, dst_ip: str, src_ip: str,
          dst_port: int, src_port: int, stream: int = 0, flags: int = 0) -> bytes:
    """A whole Ethernet frame without its FCS, which the MAC adds."""
    udp = struct.pack(">HHHH", src_port, dst_port, 8 + STREAM.size + len(samples), 0)
    ip = bytearray(struct.pack(">BBHHHBBH4s4s", 0x45, 0, 20 + len(udp) + STREAM.size + len(samples), 0, 0x4000, 64, 17, 0,
                               ipaddress.ip_address(src_ip).packed, ipaddress.ip_address(dst_ip).packed))
    ip[10:12] = struct.pack(">H", ip_checksum(bytes(ip)))
    eth = dst_mac.to_bytes(6, "big") + src_mac.to_bytes(6, "big") + b"\x08\x00"
    return eth + bytes(ip) + udp + stream_header(sequence, timestamp, stream, flags) + samples
