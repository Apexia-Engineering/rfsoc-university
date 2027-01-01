# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The timing gate and the two hardware models."""
import numpy as np
import pytest

from hardware_models import late_sum, longest_carry, torn_reads
from timing_gate import slacks, verdict

GOOD = "No timing violations => Worst Negative Slack: 0.214 ns\nNo timing violations => Worst Hold Slack: 0.010 ns\n"
BAD_SETUP = ("CRITICAL WARNING: [CASPER-1] ERROR: Found timing violations => Worst Negative Slack: -0.031 ns\n"
             "CRITICAL WARNING: [CASPER-1] ERROR: Found timing violations => Total Negative Slack: -0.212 ns\n"
             "No timing violations => Worst Hold Slack: 0.010 ns\nCreated outputs/x.fpg\n")


@pytest.mark.parametrize("log, code", [(GOOD, 0), (BAD_SETUP, 1), (GOOD.replace("0.010", "-0.002"), 1), ("Vivado failed!", 2), (GOOD.splitlines()[0], 2)])
def test_gate(log, code):
    assert verdict(log)[0] == code


def test_gate_takes_the_last_result():
    assert slacks(BAD_SETUP + GOOD)["Worst Negative"] == 0.214


def test_longest_carry():
    assert longest_carry(np.array([0xFFFFFFFF, 15, 0]), np.array([1, 35, 0])).tolist() == [32, 3, 0]


def test_a_late_carry_hides_from_random_tests():
    rng = np.random.default_rng(0)
    a, b = (rng.integers(0, 1 << 32, 100_000, dtype=np.uint64) for _ in range(2))
    assert (late_sum(a, b, -0.2) == ((a + b) & np.uint64(0xFFFFFFFF))).all()
    assert late_sum(0xFFFFFFFF, 1, -0.2)[0] == 0xF0000000 and late_sum(0xFFFFFFFF, 1, 0.0)[0] == 0


def test_torn_reads_are_common_and_big_ones_rare():
    err = np.abs(torn_reads(1_000_000))
    assert 0.02 < (err != 0).mean() < 0.09 and (err > 100).mean() < 2e-3
    assert not torn_reads(100_000, skew_ns=0.0).any()
