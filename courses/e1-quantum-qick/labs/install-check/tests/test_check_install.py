# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""E1 module 3: the rules, on the two 4x2 firmware descriptions and on broken copies of them."""
import copy
import json
import sys
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB))
import check_install as c  # noqa: E402

V1, V2 = (json.loads((LAB.parent / "simboard" / "boards" / f"rfsoc4x2_tproc{v}.json").read_text()) for v in ("v1", "v2"))


def test_good_firmwares_pass() -> None:
    assert c.judge(V1) == c.judge(V2) == []
    assert c.api(V1).startswith("v1") and c.api(V2).startswith("v2")


@pytest.mark.parametrize("pynq, n", [("3.0.1", 0), ("2.7.0", 0), ("3.1", 1), ("3.1.1", 1), ("4.0.0", 1), ("4.1.0", 1), (None, 0)])
def test_pynq_version(pynq: str | None, n: int) -> None:
    assert len(c.judge_versions(pynq, "0.2")) == n


def test_wrong_rate_is_found() -> None:
    bad = copy.deepcopy(V2)
    bad["gens"][0]["fs"] = 9600.0
    assert any("generator 0" in s for s in c.judge(bad))


def test_the_library_agrees() -> None:
    """QICK itself must accept the two descriptions and name the same SMA connectors as the course."""
    qick = pytest.importorskip("qick")
    for name in ("v1", "v2"):
        text = str(qick.QickConfig(str(LAB.parent / "simboard" / "boards" / f"rfsoc4x2_tproc{name}.json")))
        assert "DAC tile 0, blk 0 is DAC_B" in text and "ADC tile 0, blk 0 is ADC_D" in text
