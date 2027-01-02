# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""E1 module 2: against the numbers QICK itself prints for the two firmwares."""
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / os.environ.get("E1_SRC", ".")))
import board_map as bm  # noqa: E402

V1, V2 = bm.load("rfsoc4x2_tprocv1"), bm.load("rfsoc4x2_tprocv2")


def test_clocks() -> None:
    assert bm.clocks(V1) == {"tproc": 409.6, "gen": 614.4, "ro": 552.96}
    assert bm.clocks(V2) == {"tproc": 614.4, "gen": 614.4, "ro": 552.96}


@pytest.mark.parametrize("us, mhz, n", [(1, 409.6, 410), (1, 614.4, 614), (1, 552.96, 553), (62, 409.6, 25395), (1e-6, 614.4, 0)])
def test_ticks(us: float, mhz: float, n: int) -> None:
    assert bm.ticks(us, mhz) == n, f"{us} us at {mhz} MHz is {us * mhz:.3f} cycles"


def test_memories() -> None:
    assert bm.envelope_us(V2["gens"][0]) == pytest.approx(6.667, abs=0.001), "print(soc) says 65536 samples (6.667 us)"
    assert bm.trace_us(V1["readouts"][0]) == pytest.approx(7.407, abs=0.001)
    assert bm.trace_us(V2["readouts"][0]) == pytest.approx(29.630, abs=0.001)


def test_steps() -> None:
    gen, ro = V2["gens"][0], V2["readouts"][0]
    assert bm.step_hz(gen) == pytest.approx(2.289, abs=0.001)
    assert bm.step_hz(ro) == pytest.approx(1.030, abs=0.001)
    both = bm.common_step_hz(gen, ro)
    assert both == pytest.approx(20.6, abs=0.05), "the common step must be a whole number of both steps"
    for unit in (gen, ro):
        assert both / bm.step_hz(unit) == pytest.approx(round(both / bm.step_hz(unit)), abs=1e-9)
