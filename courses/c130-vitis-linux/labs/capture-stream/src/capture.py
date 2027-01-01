#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Receive a capture stream and put every sample where it belongs.

    python3 src/capture.py udp 5005 --samples 3600000 --out capture.ci16
    python3 src/capture.py tcp 5005 --samples 3600000 --out capture.ci16

Each packet says which sample it starts with, so a lost packet leaves zeros in the file and
everything after it stays in its place. The account of what was lost comes from account.py:
SRC=app uses yours.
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

LAB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB / os.environ.get("SRC", "solution")))
from account import Account  # noqa: E402

HEADER = struct.Struct("<IHHIIQQ")
MAGIC, PACKET, LOST_AT_SOURCE = 0x31504143, 1472, 1


def udp_packets(port: int, bind: str, idle: float, rcvbuf: int, ready=None):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, rcvbuf)
    got = s.getsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF) // 2       # Linux reports twice what you get
    if got < rcvbuf:
        print(f"receive buffer: asked for {rcvbuf}, got {got}. Raise net.core.rmem_max", file=sys.stderr)
    s.bind((bind, port))
    if ready:
        ready(s.getsockname()[1])
    s.settimeout(30)                            # for the first packet, then `idle`
    while True:
        try:
            yield s.recv(65536)
        except TimeoutError:
            return
        s.settimeout(idle)


def tcp_packets(port: int, bind: str, ready=None):
    """TCP is a stream of bytes. It does not keep the sender's packets together, so count."""
    with socket.create_server((bind, port)) as server:
        if ready:
            ready(server.getsockname()[1])
        conn, _ = server.accept()
    with conn:
        data = bytearray()
        while chunk := conn.recv(1 << 18):
            data += chunk
            whole = len(data) // PACKET * PACKET
            for at in range(0, whole, PACKET):
                yield bytes(data[at:at + PACKET])
            del data[:whole]
        if data:
            print(f"the stream ended inside a packet: {len(data)} bytes left over", file=sys.stderr)


def capture(packets, samples: int) -> tuple[np.ndarray, np.ndarray, Account, dict]:
    """(I/Q pairs, True where a sample arrived, the account, what the headers said)"""
    iq = np.zeros((samples, 2), dtype="<i2")
    have = np.zeros(samples, dtype=bool)
    account, info = Account(), {"bytes": 0, "strange": 0, "lost_at_source": 0, "start_ns": None}
    begin = None
    for p in packets:
        if len(p) < HEADER.size:
            info["strange"] += 1
            continue
        magic, head, flags, seq, count, first, start_ns = HEADER.unpack_from(p)
        if magic != MAGIC or head < HEADER.size or len(p) != head + 4 * count:
            info["strange"] += 1                # not ours: another program, or another version
            continue
        begin = begin or time.monotonic()
        info["end"] = time.monotonic()
        info["bytes"] += len(p)
        info["lost_at_source"] += bool(flags & LOST_AT_SOURCE)
        info["start_ns"] = start_ns
        if account.packet(seq) and first + count <= samples:
            iq[first:first + count] = np.frombuffer(p, "<i2", 2 * count, head).reshape(-1, 2)
            have[first:first + count] = True
        if first + count >= samples:
            break
    info["seconds"] = (info.get("end") or 0) - (begin or 0)
    return iq, have, account, info


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("how", choices=["udp", "tcp"])
    ap.add_argument("port", type=int, help="0 picks a free one and prints it")
    ap.add_argument("--samples", type=int, default=360_000)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--bind", default="0.0.0.0")
    ap.add_argument("--idle", type=float, default=1.0, help="UDP: give up after this many quiet seconds")
    ap.add_argument("--rcvbuf", type=int, default=4 << 20)
    ap.add_argument("--check-ramp", action="store_true", help="the samples are the sender's ramp: check every one")
    a = ap.parse_args(argv)

    def ready(port: int) -> None:
        print(f"listening on port {port}", flush=True)
    source = udp_packets(a.port, a.bind, a.idle, a.rcvbuf, ready) if a.how == "udp" else tcp_packets(a.port, a.bind, ready)
    iq, have, account, info = capture(source, a.samples)
    print(account.report())
    print(f"{int(have.sum())} of {a.samples} samples in place, {a.samples - int(have.sum())} left at zero")
    if info["seconds"] > 0:
        print(f"{info['bytes'] * 8 / info['seconds'] / 1e6:.0f} Mb/s over {info['seconds']:.2f} s")
    if info["strange"]:
        print(f"{info['strange']} packets were not ours")
    if a.out:
        iq.tofile(a.out)
    if a.check_ramp:
        n = np.flatnonzero(have)
        ok = (iq[n, 0] == n.astype("<i2")).all() and (iq[n, 1] == (n >> 16).astype("<i2")).all()
        print("ramp: every sample is right" if ok else "ramp: WRONG samples")
        return 0 if ok else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
