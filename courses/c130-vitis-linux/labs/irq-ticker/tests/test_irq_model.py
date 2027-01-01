# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The arithmetic of interrupt load, against the C model of the same processor."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import irq_model  # noqa: E402


@pytest.mark.parametrize("rate,handled,left", [
    (1e3, 1e3, 0.998), (1e5, 1e5, 0.8), (4e5, 4e5, 0.2),
    (1e6, 5e5, 0.0),          # two events per handler: every second one vanishes, and nothing else runs
])
def test_load(rate, handled, left):
    h, rest = irq_model.simulate(rate, 2e-6)
    assert h == pytest.approx(handled, rel=0.001) and rest == pytest.approx(left, abs=0.001)


def test_blocks_and_fifo():
    assert irq_model.block_rate(1228.8e6, 4096) == 300_000
    assert irq_model.fifo_time(1228.8e6, 16384) == pytest.approx(13.33e-6, rel=1e-3)
