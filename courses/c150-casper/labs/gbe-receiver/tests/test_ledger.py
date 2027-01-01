# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""Checks the ledger in starter/ (make test) or solution/ (make solution)."""
import os
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB / os.environ.get("C150_SRC", "solution")))
from ledger import Ledger  # noqa: E402


def books(counts, **kw):
    g = Ledger(**kw)
    kept = [c for c in counts if g.add(c)]
    return g, kept


def test_nothing_lost():
    g, _ = books(range(7000, 7100))
    assert (g.received, g.lost, g.gaps) == (100, 0, [])


def test_the_first_count_is_not_a_loss():
    assert books([123456])[0].lost == 0


def test_a_gap():
    g, _ = books([0, 1, 2, 6, 7])
    assert (g.received, g.lost, g.gaps) == (5, 3, [(3, 3)])
    assert abs(g.loss - 3 / 8) < 1e-12


def test_late_is_not_lost():
    g, kept = books([0, 1, 3, 2, 4])
    assert (g.received, g.late, g.lost) == (5, 1, 0)
    assert kept == [0, 1, 3, 2, 4]


def test_a_duplicate_is_kept_once():
    g, kept = books([0, 1, 1, 2, 0])
    assert (g.received, g.duplicates, g.lost) == (3, 2, 0)
    assert kept == [0, 1, 2]


def test_a_late_packet_that_comes_twice():
    g, _ = books([0, 2, 1, 1, 3])
    assert (g.received, g.late, g.duplicates, g.lost) == (4, 1, 1, 0)


def test_restart_keeps_the_old_losses():
    g, _ = books([*range(5000), *range(5003, 5010), *range(0, 50)])
    assert (g.restarts, g.lost, g.received) == (1, 3, 5057)
    assert g.duplicates == 0


def test_loss_is_never_negative():
    g, _ = books([10, 11, 9, 10, 12, 8])
    assert g.lost >= 0 and 0 <= g.loss <= 1
