# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Count lost, late and repeated packets from their sequence numbers alone."""
from __future__ import annotations


class LossMeter:
    """Feed it every sequence number in the order packets arrive.

    received    packets that arrived, each counted once
    lost        numbers that were skipped and have not turned up
    late        packets that arrived after a higher number: reordered, not lost
    repeated    packets that had already arrived
    """

    def __init__(self, first: int | None = None) -> None:
        self.next = first                 # the number we expect; None until the first packet
        self.missing: set[int] = set()
        self.received = self.late = self.repeated = 0

    @property
    def lost(self) -> int:
        return len(self.missing)

    def add(self, sequence: int) -> bool:
        """Count one packet. Returns True if its samples are new and should be kept."""
        if self.next is None:
            self.next = sequence
        if sequence >= self.next:
            self.missing.update(range(self.next, sequence))    # everything we jumped over
            self.next = sequence + 1
        elif sequence in self.missing:
            self.missing.remove(sequence)                      # it was late, not lost
            self.late += 1
        else:
            self.repeated += 1
            return False
        self.received += 1
        return True

    def finish(self, total: int) -> None:
        """Packets lost at the very end leave no gap behind them. If you know how many were sent, say so."""
        if self.next is not None and self.next < total:
            self.missing.update(range(self.next, total))
            self.next = total
