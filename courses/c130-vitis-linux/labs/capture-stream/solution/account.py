# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""What happened to the packets: an account of a stream, from the sequence numbers alone."""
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
        self.received = self.late = self.duplicate = 0
        self.next: int | None = None                # the sequence number we expect, without wrapping
        self.holes: dict[int, int] = {}             # first missing -> how many

    def unwrap(self, seq: int) -> int:
        """The full count that `seq` is the low 32 bits of: the one closest to what we expect."""
        assert self.next is not None
        step = (seq - self.next) % WRAP             # 0 to 2^32 - 1
        if step >= WRAP // 2:                       # more than half a turn ahead is really behind
            step -= WRAP
        return self.next + step

    def packet(self, seq: int) -> bool:
        """True if the packet is new, False for a copy of one that already came."""
        if self.next is None:
            self.next = seq
        n = self.unwrap(seq)
        if n >= self.next:
            if n > self.next:
                self.holes[self.next] = n - self.next
            self.next = n + 1
            self.received += 1
            return True
        for first, count in self.holes.items():     # behind: it fills a hole, or it is a copy
            if first <= n < first + count:
                del self.holes[first]
                if n > first:
                    self.holes[first] = n - first
                if n + 1 < first + count:
                    self.holes[n + 1] = first + count - n - 1
                self.late += 1
                self.received += 1
                return True
        self.duplicate += 1
        return False

    @property
    def lost(self) -> int:
        return sum(self.holes.values())

    @property
    def bursts(self) -> list[tuple[int, int]]:
        return sorted((first % WRAP, count) for first, count in self.holes.items())

    def report(self) -> str:
        total = self.received + self.lost
        share = 100 * self.lost / total if total else 0.0
        lines = [f"{self.received} packets, {self.lost} lost ({share:.2f} %), {self.late} late, {self.duplicate} twice"]
        if self.holes:
            runs = sorted(self.holes.values())
            lines.append(f"lost in {len(runs)} runs: shortest {runs[0]}, median {runs[len(runs) // 2]}, longest {runs[-1]}")
        return "\n".join(lines)
