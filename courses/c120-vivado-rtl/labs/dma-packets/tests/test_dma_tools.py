# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The DMA model, the rate sums and the gap finder."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import gap_check  # noqa: E402
import rates  # noqa: E402
import s2mm_model as dma  # noqa: E402


def test_scenarios():
    got = {name: dma.scenario(**kw) for name, kw in dma.SCENARIOS}
    status = [d.status for d in got.values()]
    assert status == [0x1002, 0x1002, 0x4011, 0x4011, 0, 0]
    assert [d.length for d in got.values()] == [65536, 65520, 65536, 65536, 65536, 0]
    assert "one beat" not in dma.explain(0x1002, 65536, 65536)
    assert "16 bytes short" in dma.explain(0x1002, 65536, 65520)


def test_length_register_width():
    d = dma.S2MM(length_width=14)
    d.run()
    d.start(65536)
    assert not d.ready                       # 65536 has no bits below bit 14: the write does nothing
    d.start(65536 + 16)
    assert d.length == 16                    # worse: this one starts, with the wrong length


def test_base_overlay_rates():
    """One channel of the base overlay: I and Q at 128 bits and 307.2 MHz into one 128-bit port at 310 MHz."""
    src, hp = rates.link("2x128@307.2"), rates.link("128@310")
    assert src == pytest.approx(9.8304e9) and hp == pytest.approx(4.96e9)
    assert rates.backlog(src, hp, 131072) == pytest.approx(64939, abs=1)
    assert rates.backlog(hp, src, 131072) == 0
    assert rates.longest_burst(hp, src, 1) == float("inf")


def test_gap_check():
    assert gap_check.find_gaps(gap_check.simulated(lost_at=None)) == []
    gaps = gap_check.find_gaps(gap_check.simulated())
    assert [at for at, _ in gaps] == [20480]
