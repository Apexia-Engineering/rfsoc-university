# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The format, and real UDP over this computer's loopback."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import netlab  # noqa: E402
import packets  # noqa: E402


def test_format():
    iq = np.arange(2048) - 1024 + 1j * (np.arange(2048) % 7)
    p = packets.build(2**40 + 5, iq)
    assert len(p) == 8256 and len(p) + packets.UDP_IP + packets.ETHERNET == 8298
    assert packets.count_of(p) == 2**40 + 5
    assert p[64:68] == (-1024).to_bytes(2, "little", signed=True) + bytes(2)    # oldest first, I first
    assert (packets.samples_of(p) == iq).all()
    with pytest.raises(ValueError):
        packets.samples_of(p[:-4])


def test_budget():
    one = packets.budget(1966.08)
    assert one["packets"] == pytest.approx(960000)
    assert one["samples_gbps"] == pytest.approx(62.91456)
    assert one["line_gbps"] == pytest.approx(63.91296)
    assert packets.budget(1966.08, 2)["line_gbps"] > 100
    assert packets.budget(1966.08, 2, 8)["line_gbps"] < 100


def test_switch_losses_are_all_found():
    rx, left_out = netlab.demo(count=1500, drops=0.02)
    assert left_out > 5
    assert rx.ledger.lost == left_out + rx.kernel_drops


def test_our_own_losses_are_ours():
    rx, left_out = netlab.demo(count=4000, stall=0.15, buffer=1 << 18)
    assert left_out == 0 and rx.kernel_drops > 0
    assert rx.ledger.lost == rx.kernel_drops


def test_late_and_twice():
    rx, _ = netlab.demo(count=1000, swap=0.05, twice=0.05)
    assert rx.ledger.late > 5 and rx.ledger.duplicates > 5
    assert rx.ledger.lost == rx.kernel_drops
