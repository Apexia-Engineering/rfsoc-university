# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The packet that CASPER's 4x2 streaming design sends, and what it costs on the wire.

    python3 packets.py                     the budget for one I/Q stream at 1966.08 MSPS
    python3 packets.py --streams 2         two of them
    python3 packets.py --streams 2 --bits 8

UDP payload, 8256 bytes: one 64-byte header, whose first 8 bytes are a packet count (little-endian),
then 128 words of 64 bytes: 2048 I/Q samples, oldest first, 16-bit little-endian, I before Q.
"""
from __future__ import annotations

import argparse
import struct
import sys

import numpy as np

HEADER = 64                     # bytes, of which the count is the first 8
SAMPLES = 2048                  # I/Q samples in a packet
PAYLOAD = HEADER + 4 * SAMPLES  # 8256
UDP_IP = 20 + 8                 # IPv4 and UDP headers: these count towards the MTU
ETHERNET = 14                   # addresses and type. A capture tool shows this and the above: 42
ON_THE_WIRE = 4 + 8 + 12        # checksum, preamble, gap between frames. No tool shows these
LINE_RATE = 100.0               # Gb/s
PORT = 60000


def build(count: int, iq: np.ndarray) -> bytes:
    """iq: 2048 complex values, or 4096 int16 in the order I, Q, I, Q."""
    if np.iscomplexobj(iq):
        iq = np.stack([iq.real, iq.imag], axis=-1).ravel()
    data = np.asarray(iq, dtype="<i2")
    if data.size != 2 * SAMPLES:
        raise ValueError(f"{data.size} values, a packet holds {2 * SAMPLES}")
    return struct.pack("<Q", count) + bytes(HEADER - 8) + data.tobytes()


def count_of(payload) -> int:
    """The packet count. Needs only the first 8 bytes."""
    return struct.unpack_from("<Q", payload)[0]


def samples_of(payload) -> np.ndarray:
    if len(payload) != PAYLOAD:
        raise ValueError(f"{len(payload)} bytes, expected {PAYLOAD}")
    v = np.frombuffer(payload, dtype="<i2", offset=HEADER).astype(np.float32)
    return v[0::2] + 1j * v[1::2]


def budget(msps: float, streams: int = 1, bits: int = 16, samples: int = SAMPLES) -> dict:
    """Gb/s and packets for `streams` I/Q streams of `bits` bits for each I and Q."""
    data = samples * 2 * bits / 8
    wire = HEADER + data + UDP_IP + ETHERNET + ON_THE_WIRE
    packets = streams * msps * 1e6 / samples
    return {"samples_gbps": packets * data * 8 / 1e9, "line_gbps": packets * wire * 8 / 1e9,
            "packets": packets, "mtu": HEADER + data + UDP_IP, "efficiency": data / wire}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--msps", type=float, default=1966.08, help="I/Q rate of one stream")
    ap.add_argument("--streams", type=int, default=1)
    ap.add_argument("--bits", type=int, default=16, choices=(4, 8, 16), help="bits for each of I and Q")
    ap.add_argument("--samples", type=int, default=SAMPLES, help="I/Q samples in a packet")
    a = ap.parse_args(argv)
    b = budget(a.msps, a.streams, a.bits, a.samples)
    print(f"samples  {b['samples_gbps']:7.2f} Gb/s")
    print(f"line     {b['line_gbps']:7.2f} Gb/s of {LINE_RATE:.0f}, {100 * b['efficiency']:.1f} % of it samples")
    print(f"packets  {b['packets']:7.0f} /s, each {b['mtu']:.0f} bytes against the MTU")
    print("fits" if b["line_gbps"] < LINE_RATE else "DOES NOT FIT")
    return 0 if b["line_gbps"] < LINE_RATE else 1


if __name__ == "__main__":
    sys.exit(main())
