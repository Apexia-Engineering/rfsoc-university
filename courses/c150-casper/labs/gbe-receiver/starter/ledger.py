# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Who is missing? Keeps the books on packet counts.

This version only knows that a count can skip ahead. Real networks also deliver late, deliver
twice, and the sender can be restarted. Make the tests pass: make test."""


class Ledger:
    """Call add(count) for each packet in the order it arrives. Then read the totals.

    A packet can be in order, it can skip ahead (the ones between are missing, for now), it can
    fill a hole (late), it can come twice (duplicate), or the count can start again (restart)."""

    def __init__(self, window: int = 1024):
        self.window = window            # further back than this is a restart, not a late packet
        self.next = None                # the count we expect
        self.received = self.late = self.duplicates = self.restarts = 0
        self.gaps: list[tuple[int, int]] = []       # (first missing count, how many), as first seen
        self.lost = 0

    def add(self, count: int) -> bool:
        """True if the packet is new, so its samples should be kept."""
        if self.next is not None:
            self.lost += count - self.next          # wrong as soon as anything comes late or twice
        self.next = count + 1
        self.received += 1
        return True

    @property
    def loss(self) -> float:
        sent = self.received + self.lost
        return self.lost / sent if sent else 0.0
