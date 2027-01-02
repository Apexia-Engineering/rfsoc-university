# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""F4 module 9: the delay measurements and the multiplier budget, on cases with known answers."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import budget  # noqa: E402
import latency  # noqa: E402


@pytest.mark.parametrize("delay", [0, 3, 17])
def test_delays(delay: int) -> None:
    x = np.random.default_rng(1).normal(size=500)
    y = np.concatenate([np.zeros(delay), x])[:500]
    assert latency.peak_delay(x, y) == delay
    assert latency.first_response(x, y) == delay


def test_budget() -> None:
    assert [budget.multipliers(s, 307.2) for s in budget.DDC] == [2, 0, 2]
    assert [budget.multipliers(s, 245.76) for s in budget.DDC] == [4, 0, 4]     # a slower clock costs a whole unit each
    assert budget.multipliers(budget.Stage("fir", 307.2, 33), 307.2) == 33
