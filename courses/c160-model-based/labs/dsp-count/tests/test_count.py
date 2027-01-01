# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""The DSP counts in the lesson. If a new Yosys changes one, the lesson needs the new number."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import count  # noqa: E402


def test_counts_in_the_lesson():
    mults = [(27, 18), (28, 18), (27, 19), (36, 16), (32, 32)]
    firs = [count.FIRS[0][1], count.FIRS[1][1], count.FIRS[4][1]]
    jobs = [("mult", dict(A=a, B=b)) for a, b in mults] + [("fir_types", p) for p in firs]
    assert count.dsps(jobs) == [1, 2, 2, 2, 4, 8, 16, 64]
