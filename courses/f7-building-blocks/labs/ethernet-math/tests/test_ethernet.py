# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F7 module 14: framing overhead, and a PRBS checker that counts errors."""
from __future__ import annotations

import os
import sys
from pathlib import Path

import numpy as np
import pytest

LAB = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(LAB), str(LAB / os.environ.get("F7_SRC", "work"))]

import ethernet  # noqa: E402
import prbs  # noqa: E402


def test_overhead() -> None:
    """8 preamble, 14 header, 20 IP, 8 UDP, 4 FCS and 12 gap: 66 bytes around every payload."""
    assert ethernet.wire_bytes(1472) == 1538
    assert ethernet.wire_bytes(8972) == 9038


def test_smallest_frame() -> None:
    """A frame has at least 64 bytes, so any payload up to 18 bytes costs the same 84."""
    assert ethernet.wire_bytes(18) == ethernet.wire_bytes(1) == 84
    assert ethernet.packets_per_second(18) == pytest.approx(148.81e6, rel=1e-4)


def test_goodput() -> None:
    assert ethernet.goodput(1472) == pytest.approx(95.71, abs=0.01)
    assert ethernet.goodput(8972) == pytest.approx(99.27, abs=0.01)


def test_one_receiver_channel() -> None:
    """2457.6 MSPS of 16-bit I and Q is 78.6 Gb/s. It fits, but not in small packets."""
    assert ethernet.fits(2457.6, 16, 8192)
    assert ethernet.fits(2457.6, 16, 1024)
    assert not ethernet.fits(2457.6, 16, 128)
    assert not ethernet.fits(3120.0, 16, 8192), "99.84 Gb/s is under the line rate but over the goodput"


def test_prbs_follows_its_own_rule() -> None:
    bits = prbs.prbs31(100_000)
    assert prbs.rule_breaks(bits) == 0
    assert abs(bits.mean() - 0.5) < 0.01


def test_prbs_counts_errors() -> None:
    bits = prbs.prbs31(100_000)
    for at in (1000, 40_000, 77_777):
        bits[at] ^= 1
    assert prbs.rule_breaks(bits) == 9


def test_the_wrong_pattern_looks_random() -> None:
    """Bits that are not PRBS-31 at all break the rule half of the time."""
    noise = np.random.default_rng(1).integers(0, 2, 100_000, dtype=np.uint8)
    assert 0.48 < prbs.rule_breaks(noise) / len(noise) < 0.52


def test_how_long_to_run() -> None:
    assert prbs.ber_limit(3e12) == pytest.approx(1e-12, rel=0.01)
    assert prbs.seconds_to_prove(1e-12, 25.78125) == pytest.approx(116.2, abs=0.1)
