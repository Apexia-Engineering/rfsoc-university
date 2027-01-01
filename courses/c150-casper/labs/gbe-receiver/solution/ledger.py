# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Who is missing? Keeps the books on packet counts."""


class Ledger:
    """Call add(count) for each packet in the order it arrives. Then read the totals.

    A packet can be in order, it can skip ahead (the ones between are missing, for now), it can
    fill a hole (late), it can come twice (duplicate), or the count can start again (restart)."""

    def __init__(self, window: int = 1024):
        self.window = window            # further back than this is a restart, not a late packet
        self.next = None                # the count we expect
        self.holes: set[int] = set()    # counts that were skipped and may still come
        self.received = self.late = self.duplicates = self.restarts = 0
        self.gaps: list[tuple[int, int]] = []       # (first missing count, how many), as first seen
        self._closed = 0                # losses from before a restart

    def add(self, count: int) -> bool:
        """True if the packet is new, so its samples should be kept."""
        if self.next is None or count == self.next:
            self.next = count + 1
        elif count > self.next:
            self.gaps.append((self.next, count - self.next))
            self.holes.update(range(self.next, count))
            self.next = count + 1
        elif count in self.holes:
            self.holes.remove(count)
            self.late += 1
        elif self.next - count > self.window:
            self._closed += len(self.holes)
            self.holes.clear()
            self.restarts += 1
            self.next = count + 1
        else:
            self.duplicates += 1
            return False
        self.received += 1
        return True

    @property
    def lost(self) -> int:
        return self._closed + len(self.holes)

    @property
    def loss(self) -> float:
        sent = self.received + self.lost
        return self.lost / sent if sent else 0.0
