#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Receive CASPER's 4x2 sample packets, and account for every one that does not come.

    python3 netlab.py demo                         a sender and a receiver on this computer
    python3 netlab.py demo --switch-drops 0.01     a switch in between that loses 1 %
    python3 netlab.py demo --stall 0.3             a receiver that is busy for 0.3 s
    python3 netlab.py listen --seconds 2           a real board, sending to this computer's port 60000

The receiver asks Linux how many packets it threw away because our buffer was full. What is missing
and was not thrown away here was lost before it reached us. Linux only. Needs NumPy.
"""
from __future__ import annotations

import argparse
import os
import random
import socket
import struct
import sys
import threading
import time
from pathlib import Path

import numpy as np

import packets

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / os.environ.get("C150_SRC", "solution")))
from ledger import Ledger  # noqa: E402

SO_RXQ_OVFL = 40                # <asm-generic/socket.h>: each packet carries the kernel's drop count


class Receiver:
    def __init__(self, host: str = "0.0.0.0", port: int = packets.PORT, buffer: int = 1 << 23):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, buffer)
        self.sock.setsockopt(socket.SOL_SOCKET, SO_RXQ_OVFL, 1)
        self.sock.bind((host, port))
        self.sock.settimeout(0.3)
        self.ledger = Ledger()
        self.kernel_drops = self.runts = self.bytes = 0
        self.first = self.last = 0.0
        self.peak = 0.0

    @property
    def port(self) -> int:
        return self.sock.getsockname()[1]

    @property
    def buffer(self) -> int:
        """Bytes that Linux really gave us. It doubles what you ask for, up to rmem_max."""
        return self.sock.getsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF)

    def run(self, seconds: float = 60.0, stall: float = 0.0, until=None) -> None:
        """Receive until nothing has come for 0.3 s after the first packet, or the time is up."""
        room = bytearray(packets.PAYLOAD + 64)
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            try:
                size, extra, _, _ = self.sock.recvmsg_into([room], 64)
            except socket.timeout:
                if self.ledger.received and (until is None or until()):
                    break
                continue
            now = time.monotonic()
            self.first = self.first or now
            self.last = now
            for _, kind, value in extra:
                if kind == SO_RXQ_OVFL:
                    self.kernel_drops = struct.unpack("I", value[:4])[0]
            if size != packets.PAYLOAD:
                self.runts += 1
                continue
            self.bytes += size
            if self.ledger.add(packets.count_of(room)) and self.ledger.received % 64 == 1:
                v = np.frombuffer(room, "<i2", 2 * packets.SAMPLES, packets.HEADER)
                self.peak = max(self.peak, float(np.abs(v.astype(float)).max()) / 2**15)
            if stall and self.ledger.received == 100:
                time.sleep(stall)                       # somebody drew a plot in this thread
        self.sock.close()

    def report(self) -> str:
        g, took = self.ledger, max(self.last - self.first, 1e-9)
        before = max(g.lost - self.kernel_drops, 0)
        return "\n".join([
            f"received {g.received}, late {g.late}, duplicates {g.duplicates}, restarts {g.restarts}, "
            f"wrong size {self.runts}",
            f"lost     {g.lost} ({100 * g.loss:.3f} %) in {len(g.gaps)} gaps, "
            f"longest {max((n for _, n in g.gaps), default=0)}",
            f"         {min(self.kernel_drops, g.lost)} thrown away by this computer, {before} lost before it",
            f"rate     {8 * self.bytes / took / 1e9:.2f} Gb/s, {g.received / took:.0f} packets/s, "
            f"largest sample {self.peak:.3f} of full scale",
        ])


def send(port: int, count: int, drops: float = 0.0, swap: float = 0.0, twice: float = 0.0,
         restart_at: int | None = None, pause: float = 0.0, seed: int = 2, start: int = 0) -> int:
    """Stand in for the FPGA and the switch. Returns how many packets it did not deliver."""
    rng, out = random.Random(seed), socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    n = np.arange(packets.SAMPLES)
    iq = np.round(0.25 * 32767 * np.exp(2j * np.pi * 100 * n / packets.SAMPLES))
    body = packets.build(0, iq)[8:]
    left_out, held = 0, None
    for k in range(count):
        number = start + k if restart_at is None or k < restart_at else k - restart_at
        p = struct.pack("<Q", number) + body
        if 0 < k < count - 1 and rng.random() < drops:      # a hole needs a packet on both sides
            left_out += 1
            continue
        if held is None and rng.random() < swap:
            held = p
            continue
        out.sendto(p, ("127.0.0.1", port))
        if rng.random() < twice:
            out.sendto(p, ("127.0.0.1", port))
        if held is not None:
            out.sendto(held, ("127.0.0.1", port))
            held = None
        if pause and k % 16 == 15:
            time.sleep(pause)
    if held is not None:
        out.sendto(held, ("127.0.0.1", port))
    out.close()
    return left_out


def demo(count: int = 5000, drops: float = 0.0, stall: float = 0.0, pause: float = 0.002,
         buffer: int = 1 << 23, **kw) -> tuple[Receiver, int]:
    rx, done = Receiver("127.0.0.1", 0, buffer), threading.Event()
    t = threading.Thread(target=rx.run, kwargs={"stall": stall, "until": done.is_set})
    t.start()
    left_out = send(rx.port, count, drops, pause=pause, **kw)
    done.set()
    t.join()
    return rx, left_out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="what", required=True)
    d = sub.add_parser("demo", help="both ends on this computer")
    d.add_argument("--count", type=int, default=5000)
    d.add_argument("--switch-drops", type=float, default=0.0, help="fraction lost on the way")
    d.add_argument("--stall", type=float, default=0.0, help="seconds the receiver stops to do something else")
    d.add_argument("--fast", action="store_true", help="send as fast as Python can")
    li = sub.add_parser("listen", help="packets from a board")
    li.add_argument("--port", type=int, default=packets.PORT)
    li.add_argument("--seconds", type=float, default=2.0)
    a = ap.parse_args(argv)
    if a.what == "demo":
        rx, _ = demo(a.count, a.switch_drops, a.stall, 0.0 if a.fast else 0.002)
    else:
        rx = Receiver(port=a.port)
        print(f"listening on port {rx.port}, {rx.buffer // 1024} KiB of buffer")
        rx.run(seconds=a.seconds)
    print(rx.report() if rx.ledger.received else "nothing came")
    return 0 if rx.ledger.received else 1


if __name__ == "__main__":
    sys.exit(main())
