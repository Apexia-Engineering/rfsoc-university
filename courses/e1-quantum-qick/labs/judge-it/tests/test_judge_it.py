# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
"""E1 module 5: judge.py objects to the bad records and to no good one. A time in the wrong clock is the exception."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import judge_it as j  # noqa: E402

NEEDS_A_MEMORY = {7}         # consistent in itself: only last week's value, or the ratio of the clocks, gives it away


@pytest.mark.parametrize("number", range(1, len(j.RECORDS) + 1))
def test_record(number: int) -> None:
    r = j.RECORDS[number - 1]
    text, says = j.facts(r)
    assert bool(says) != (r.good or number in NEEDS_A_MEMORY), f"{text}: {says}"


def test_the_wrong_clock_shows_as_a_ratio() -> None:
    d = [j.judge.fit_decay(**{"t": r["x"], "y": r["y"]}).t1 for r in (j.RECORDS[0].make(), j.RECORDS[6].make())]
    assert d[1] / d[0] == pytest.approx(1.5, rel=0.12)


def test_scoring(tmp_path: Path) -> None:
    calls = tmp_path / "calls.txt"
    calls.write_text("# mine\n" + "\n".join(f"{i} {'believe' if r.good else 'doubt'} because" for i, r in enumerate(j.RECORDS, 1)))
    assert j.score(calls) == len(j.RECORDS)
    calls.write_text("1 doubt\n2\n")
    assert j.score(calls) == 0
