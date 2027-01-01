# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
import copy
import json
import os
import sys
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB / os.environ.get("C150_SRC", "solution")))
from diagnose import diagnose  # noqa: E402

CASES = json.loads((LAB / "cases.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("n", range(1, len(CASES) + 1))
def test_case(n):
    case = CASES[n - 1]
    assert diagnose(copy.deepcopy(case["evidence"])) == case["answer"], case["why"]


def test_the_lowest_layer_wins():
    """Everything wrong at once: only the link is worth reporting."""
    e = copy.deepcopy(CASES[1]["evidence"])
    e.update(board_id=0, fft_overflow=1)
    assert diagnose(e) == "link"
