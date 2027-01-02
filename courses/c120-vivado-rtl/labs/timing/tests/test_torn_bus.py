# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import torn_bus as t  # noqa: E402


def share(old, new, spread, period=3.255):
    seen = t.torn(old, new, spread, period)
    return 1 - (seen[old] + seen[new]) / sum(seen.values())


def test_share_follows_the_window():
    """Between the first and the last changing bit to arrive, every read is wrong."""
    wrong = share(0xFFF, 0x1000, 0.6)
    assert 0.1 < wrong < 0.6 / 3.255
    assert share(0xFFF, 0x1000, 0.3) < wrong
    assert share(0xFFF, 0x1000, 0) == 0


def test_one_changing_bit_is_always_right():
    """Gray code in one line: if only one bit moves, a read is old or new and never anything else."""
    assert share(0b0110, 0b0111, 2.0) == 0
