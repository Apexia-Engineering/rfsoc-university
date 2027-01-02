# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""What happened to the packets: an account of a stream, from the sequence numbers alone.

Your file. packet() below is the version that everybody writes first. It is right until a packet
comes late, comes twice, or the counter passes 2^32. Run `make test`, and make it right.
"""
from __future__ import annotations

WRAP = 1 << 32


class Account:
    """Call packet(seq) for every packet that arrives, in the order of arrival.

    received    different packets that arrived
    lost        packets that are missing so far
    late        packets that came after a later one
    duplicate   packets that came again
    bursts      lost packets in runs: [(first missing seq, how many), ...]
    """

    def __init__(self) -> None:
        self.received = self.late = self.duplicate = self.lost = 0
        self.next: int | None = None
        self.bursts: list[tuple[int, int]] = []

    def packet(self, seq: int) -> bool:
        """True if the packet is new, False for a copy of one that already came."""
        if self.next is not None and seq != self.next:
            self.lost += seq - self.next
            self.bursts.append((self.next, seq - self.next))
        self.next = seq + 1
        self.received += 1
        return True

    def report(self) -> str:
        total = self.received + self.lost
        share = 100 * self.lost / total if total else 0.0
        lines = [f"{self.received} packets, {self.lost} lost ({share:.2f} %), {self.late} late, {self.duplicate} twice"]
        if self.bursts:
            runs = sorted(count for _, count in self.bursts)
            lines.append(f"lost in {len(runs)} runs: shortest {runs[0]}, median {runs[len(runs) // 2]}, longest {runs[-1]}")
        return "\n".join(lines)
