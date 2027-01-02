# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""E1 module 6: the judge on made-up records, and both scripts as far as they go without a board."""
import sys
from pathlib import Path

import numpy as np
import pytest

LAB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB))
import verdict  # noqa: E402


def record(stretch: float = 1.0, drift: float = 0.0, top: float = 1.0, longer: float = 1.0) -> dict[str, np.ndarray]:
    rng = np.random.default_rng(1)
    t = 0.1 + np.arange(1106) / 552.96
    on = (t > 0.35) & (t < 0.35 + 0.3 * longer)
    noise = rng.normal(0, 2, len(t)) + 1j * rng.normal(0, 2, len(t))
    g = np.linspace(0, 1, 21)
    d = np.linspace(0.1, 1.0, 7)
    return {"t": t, "trace": 1200 * on + noise, "runs": 180 * np.exp(1j * drift * np.arange(8)), "gains": g,
            "means": np.minimum(600 * g, 600 * top), "delays": d, "seen": stretch * d + rng.normal(0, 5e-4, 7),
            "length": np.array(0.3)}


def test_good_record_passes() -> None:
    facts, wrong = verdict.judge(record())
    assert len(facts) == 4 and wrong == []


@pytest.mark.parametrize("fault, word", [
    ({"stretch": 614.4 / 409.6}, "wrong clock"), ({"longer": 614.4 / 552.96}, "ratio 1.1"),
    ({"drift": 0.3}, "run to run"), ({"top": 0.7}, "clipping")])
def test_each_fault_is_named(fault: dict, word: str) -> None:
    wrong = verdict.judge(record(**fault))[1]
    assert len(wrong) == 1 and word in wrong[0]


def test_no_cable() -> None:
    d = record()
    d["trace"] = d["trace"] - 1200 * (np.abs(d["trace"]) > 600)
    assert "no clear pulse" in verdict.judge(d)[1][0]


@pytest.mark.parametrize("loss, wrong", [(6.0, 0), (-3.0, 1)])
def test_version_2_script_on_the_simulated_cable(loss: float, wrong: int) -> None:
    pytest.importorskip("qick", reason="pip install qick")
    import loopback_v2 as v2
    from simboard.chip import Cable
    from simboard.qicksim import SimSoc
    assert len(verdict.judge(v2.measure(SimSoc(Cable(loss_db=loss)), v2.CFG))[1]) == wrong


def test_version_1_script_compiles_with_the_right_ticks() -> None:
    pytest.importorskip("qick", reason="pip install qick")
    import loopback_v1 as v1
    from qick import QickConfig
    asm = v1.program(QickConfig(str(v1.BOARD)), wait=0.5).asm()
    assert "length = 184" in asm                          # 0.3 us at 614.4 MHz, the generator's clock
    assert "$16, 41;" in asm                               # 0.1 us at 409.6 MHz, the tProcessor's clock
    assert "$27, 328" in asm                              # 0.8 us at 409.6 MHz
