# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""All four ways give the same answer, so the times compare like with like."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import bench  # noqa: E402


def test_same_answer_four_ways():
    bench.build()
    n = 3000
    answers = {name: fn(n) for name, (fn, _) in bench.WAYS.items()}
    assert len(set(answers.values())) == 1, answers


def test_array_beats_loop():
    fast, _, _ = bench.speed("NumPy, whole array at once", 0.2)
    slow, _, _ = bench.speed("Python, sample by sample", 0.2)
    assert fast > 5 * slow
