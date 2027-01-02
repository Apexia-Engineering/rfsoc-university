# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The sums in the lesson, and the three verdicts."""
from pathlib import Path

import pytest

import budget

LAB = Path(__file__).resolve().parent.parent


def test_one_converter():
    x = budget.rates(4915.2, 307.2)
    assert x["per_clock"] == 16 and x["bus_bits"] == 256
    assert x["gbps"] == pytest.approx(78.6432)
    assert x["bram_us"] == pytest.approx(506.25)     # 1080 x 36 Kb at 78.6 Gb/s
    assert x["uram_us"] == pytest.approx(300.0)
    assert x["ddr_share"] == pytest.approx(0.512)
    assert x["dsp_per_sample"] == pytest.approx(267)


def test_clbs_add_up():
    """Eight LUTs and sixteen flip-flops to a CLB must give the same number of CLBs."""
    for dev in budget.DEVICES.values():
        assert dev["lut"] / 8 == dev["ff"] / 16 == int(dev["lut"] / 8)


def test_receiver_is_tight_on_dsp():
    used = budget.totals(budget.read(LAB / "receiver.csv"))
    assert used["dsp"] == 4096 and used["uram"] == 64
    assert "past 80 %" in budget.verdict(used)[0]


@pytest.mark.parametrize(
    ("used", "word"),
    [({"lut": 1e5, "ff": 1e5, "bram": 100, "uram": 0, "dsp": 500}, "fits"),
     ({"lut": 360_000, "ff": 1e5, "bram": 900, "uram": 0, "dsp": 500}, "both past"),
     ({"lut": 1e5, "ff": 1e5, "bram": 1081, "uram": 0, "dsp": 500}, "does not fit: BRAM")],
)
def test_verdicts(used, word):
    assert word in budget.verdict(used)[0]
