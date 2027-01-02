#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Receive the stream, put every sample where its timestamp says, and account for every packet.

    python3 receiver.py --total 5000                the sender's packets, on port 60000
    python3 receiver.py --total 5000 --save x.npy   and keep the samples, zeros where packets are missing
    sudo python3 receiver.py --raw enp1s0f0 --format casper --total 4096      the CASPER 4x2 stream

It uses lossmeter.py from solution/ if C230_SRC=solution, else yours from work/. 230 module 6.
"""
from __future__ import annotations

import argparse
import os
import socket
import struct
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE / os.environ.get("C230_SRC", "work")), str(HERE.parent)]
import framing  # noqa: E402
from lossmeter import LossMeter  # noqa: E402


def kernel_drops(port: int) -> int | None:
    """Packets Linux threw away because this socket's buffer was full. None on other systems."""
    try:
        lines = Path("/proc/net/udp").read_text().splitlines()[1:]
    except OSError:
        return None
    return sum(int(f[-1]) for f in map(str.split, lines) if int(f[1].split(":")[1], 16) == port)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, default=60000)
    ap.add_argument("--total", type=int, required=True, help="packets to expect")
    ap.add_argument("--bytes", type=int, default=8192, help="sample bytes in a packet")
    ap.add_argument("--rcvbuf", type=int, default=4 << 20, help="socket buffer to ask for, in bytes")
    ap.add_argument("--idle", type=float, default=2.0, help="stop after this many quiet seconds")
    ap.add_argument("--raw", metavar="IFACE", help="read whole frames from a network interface (Linux, root)")
    ap.add_argument("--format", choices=["230", "casper"], default="230")
    ap.add_argument("--save", type=Path)
    a = ap.parse_args()

    if a.raw:
        s = socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.htons(0x0800))
        s.bind((a.raw, 0))
        skip = 42                                             # Ethernet, IPv4 and UDP headers
    else:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.bind(("", a.port))
        skip = 0
    s.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, a.rcvbuf)
    granted = s.getsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF)
    print(f"listening; asked for a {a.rcvbuf} byte buffer, the kernel reports {granted}", flush=True)

    header = 64 if a.format == "casper" else framing.STREAM.size
    size = header + a.bytes
    out = np.zeros(a.total * a.bytes // 2, dtype="<i2")       # zeros mark what never came
    store = memoryview(out).cast("B")
    buf = bytearray(65536)
    view = memoryview(buf)
    meter, first_ts, strangers = LossMeter(None if a.format == "casper" else 0), None, 0
    s.settimeout(30.0)
    begin = last = 0.0
    while meter.received < a.total:
        try:
            n, addr = s.recvfrom_into(buf)
        except (TimeoutError, socket.timeout):
            break
        if a.raw and (addr[2] == 4 or buf[23] != 17 or struct.unpack_from(">H", buf, 36)[0] != a.port):
            continue                                          # our own outgoing copy, or not our UDP port
        if n - skip != size:
            strangers += 1
            continue
        last = time.perf_counter()
        if not begin:
            begin = last
            s.settimeout(a.idle)
        if a.format == "casper":                              # a 64-bit count, then 56 unused bytes
            seq = struct.unpack_from("<Q", buf, skip)[0]
            ts = seq * (a.bytes // 4)
        else:
            try:
                h = framing.parse(view[skip: skip + header])
            except ValueError:
                strangers += 1
                continue
            seq, ts = h.sequence, h.timestamp
        if first_ts is None:
            first_ts = ts if a.format == "casper" else 0
        at = (ts - first_ts) * 4                              # where in the output these samples belong
        if meter.add(seq) and 0 <= at <= len(store) - a.bytes:
            store[at: at + a.bytes] = view[skip + header: skip + size]
        if a.format == "casper" and meter.next is not None and ts - first_ts >= (a.total - 1) * (a.bytes // 4):
            break
    if a.format == "230":
        meter.finish(a.total)
    took = max(last - begin, 1e-9)
    drops = None if a.raw else kernel_drops(a.port)
    print(f"received {meter.received} of {a.total} packets in {took:.2f} s: {meter.received * a.bytes * 8 / took / 1e6:.0f} Mb/s of samples")
    print(f"lost {meter.lost} ({meter.lost / a.total:.3%}), late {meter.late}, repeated {meter.repeated}, not ours {strangers}")
    if drops is not None:
        print(f"the kernel dropped {drops} at this socket, so {meter.lost - drops} went missing before it")
    if a.save:
        np.save(a.save, out)


if __name__ == "__main__":
    main()
