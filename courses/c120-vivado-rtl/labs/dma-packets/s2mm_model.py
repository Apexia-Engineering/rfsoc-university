#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""A model of the receive side (S2MM) of AMD's AXI DMA in simple mode, and the ways to misuse it.

    python3 s2mm_model.py                      all the scenarios in one table
    python3 s2mm_model.py --status 0x00000000 --wrote 65536 --read 65536    what does this mean?

It models registers and bytes, not clocks. The behaviour is what PG021 describes:
  * writing LENGTH starts a transfer, and a length of zero has no effect
  * only the low `length_width` bits of LENGTH exist (the IP's "Width of Buffer Length Register")
  * the transfer ends with the beat that carries TLAST; LENGTH then reads the bytes received
  * a packet longer than LENGTH sets DMAIntErr and halts the channel. PG021 also calls this
    case undefined, so a design must not depend on it
"""
from __future__ import annotations

import argparse

HALTED, IDLE, INT_ERR, SLV_ERR, DEC_ERR = 1 << 0, 1 << 1, 1 << 4, 1 << 5, 1 << 6
IOC, ERR_IRQ = 1 << 12, 1 << 14      # "a transfer finished" and "an error happened"; software clears them


class S2MM:
    def __init__(self, beat_bytes: int = 16, length_width: int = 26):
        self.beat_bytes, self.length_width = beat_bytes, length_width
        self.status = HALTED
        self.length = 0                 # the LENGTH register, as software reads it
        self.memory = bytearray()
        self.busy = False
        self._got = 0

    def run(self) -> None:
        """DMACR.RS = 1"""
        self.status &= ~HALTED

    def start(self, nbytes: int) -> None:
        """Write LENGTH. The bits above the register's width do not exist."""
        nbytes &= (1 << self.length_width) - 1
        if nbytes == 0 or self.status & HALTED:
            return
        self.length, self._got, self.memory = nbytes, 0, bytearray()
        self.status &= ~(IDLE | IOC)
        self.busy = True

    @property
    def ready(self) -> bool:
        return self.busy

    def beat(self, data: bytes, last: bool) -> None:
        """One accepted beat of the stream."""
        assert self.busy, "a beat moved while TREADY was low"
        self._got += self.beat_bytes
        if self._got > self.length:
            self.status |= INT_ERR | ERR_IRQ | HALTED
            self.busy = False
            return
        self.memory += data
        if last:
            self.length = self._got
            self.status |= IDLE | IOC
            self.busy = False


def explain(status: int, wrote: int, read: int) -> str:
    """What a stuck or finished transfer is telling you. wrote and read are the LENGTH register."""
    if status & DEC_ERR:
        return "DMADecErr: the address is a hole in this DMA's own map. Check the Address Editor for the DMA, not the PS."
    if status & SLV_ERR:
        return "DMASlvErr: the memory answered with an error. Check the address and the port's settings."
    if status & INT_ERR:
        return "DMAIntErr: the packet is longer than LENGTH, or TLAST is missing. The channel needs a reset."
    if status & HALTED:
        return "Halted with no error: the channel was never started (DMACR.RS = 0)."
    if status & IDLE:
        if read < wrote:
            return f"Done, {wrote - read} bytes short: TLAST came early. The rest of the buffer is old data."
        return "Done, and the whole buffer was filled."
    return "Running, not idle, no error: it waits for beats or for TLAST. Look at TVALID and TLAST, not at the DMA."


def scenario(packet: int | None, length: int, offered: int, **kw) -> S2MM:
    """`offered` beats with TLAST on beat `packet` (None for never), into a buffer of `length` bytes."""
    dma = S2MM(**kw)
    dma.run()
    dma.start(length)
    for n in range(offered):
        if not dma.ready:
            break
        dma.beat(n.to_bytes(4, "little") * (dma.beat_bytes // 4), packet is not None and n == packet - 1)
    return dma


SCENARIOS = [
    ("packet and length agree", dict(packet=4096, length=65536, offered=9999)),
    ("TLAST one beat early", dict(packet=4095, length=65536, offered=9999)),
    ("TLAST one beat late", dict(packet=4097, length=65536, offered=9999)),
    ("no TLAST, endless stream", dict(packet=None, length=65536, offered=9999)),
    ("no TLAST, stream stops in time", dict(packet=None, length=65536, offered=4096)),
    ("LENGTH register only 14 bits wide", dict(packet=4096, length=65536, offered=9999, length_width=14)),
]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--status", type=lambda s: int(s, 0), help="S2MM_DMASR, register offset 0x34")
    ap.add_argument("--wrote", type=lambda s: int(s, 0), default=0, help="what you wrote to S2MM_LENGTH")
    ap.add_argument("--read", type=lambda s: int(s, 0), default=0, help="what S2MM_LENGTH reads now")
    args = ap.parse_args()
    if args.status is not None:
        print(explain(args.status, args.wrote, args.read))
        return
    print("buffer 65536 bytes = 4096 beats of 16 bytes\n")
    print(f"{'scenario':<35} {'DMASR':>10} {'LENGTH':>7} {'written':>8}")
    for name, kw in SCENARIOS:
        d = scenario(**kw)
        print(f"{name:<35} 0x{d.status:08X} {d.length:>7} {len(d.memory):>8}")


if __name__ == "__main__":
    main()
