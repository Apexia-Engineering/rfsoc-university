# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F8 module 1: the streaming filters must give exactly what the array version gives."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

import f8lab

LAB = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB))
from budget import budget  # noqa: E402
from smooth_numpy import smooth  # noqa: E402

stream = f8lab.load(LAB / f8lab.which() / "stream.py", f"stream_{f8lab.which()}")
X = np.random.default_rng(1).integers(-128, 128, size=1000)


def same(got, want) -> None:
    got, want = [int(v) for v in got], [int(v) for v in want]
    assert len(got) == len(want), f"{len(got)} outputs, expected {len(want)}"
    for n, (g, w) in enumerate(zip(got, want)):
        assert g == w, f"y[{n}] is {g}, expected {w}"


def test_sample_by_sample():
    f = stream.Smooth3()
    same([f.step(int(v)) for v in X], smooth(X))


@pytest.mark.parametrize("size", [1, 2, 7, 100, 1000])
def test_blocks_of_any_size(size):
    f = stream.BlockFilter()
    out = np.concatenate([f.process(X[i : i + size]) for i in range(0, len(X), size)])
    same(out, smooth(X))


def test_budget_counts():
    b = budget(rate=1e6, taps=64, cpu=168e6)
    assert b["need"] == 64e6 and round(b["cpu_load"], 3) == 0.381 and b["multipliers"] == 1
    b = budget(rate=1.2e9, taps=64, cpu=168e6, is_complex=True)
    assert b["samples_per_clock"] == 4 and b["multipliers"] == 512
