# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""E1 module 1: the script, and through it the whole simulated bench."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import shot_by_shot as s  # noqa: E402


@pytest.mark.parametrize("turns, low, high", [(0.0, 0.02, 0.07), (0.25, 0.44, 0.54), (0.5, 0.90, 0.96), (1.0, 0.02, 0.10)])
def test_fraction_follows_the_angle(turns: float, low: float, high: float) -> None:
    assert low < s.answers(turns, 4000)[1].mean() < high


def test_scatter_shrinks_with_the_root_of_the_shots() -> None:
    bits = s.answers(0.25, 40000)[1]
    small, large = (bits.reshape(-1, n).mean(1).std() for n in (100, 1000))
    assert small == pytest.approx(0.05, rel=0.15)
    assert small / large == pytest.approx(np.sqrt(10), rel=0.35)


def test_no_rest_no_contrast() -> None:
    assert s.answers(0.5, 4000, relax=5.0)[1].mean() < 0.7
